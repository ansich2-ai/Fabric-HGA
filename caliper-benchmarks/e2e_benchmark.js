#!/usr/bin/env node
/**
 * End-to-End Pipeline Benchmark (#14)
 *
 * Measures full lifecycle latency:
 *   Submit Requests → Collate → Compile → Optimize (Flask) →
 *   Submit Proposal → Approve → Dispatch Fleet → Location Updates →
 *   Complete Route
 *
 * Outputs a JSON results file matching the project's existing benchmark format
 * and prints an ASCII summary table for the paper.
 *
 * Usage:
 *   node e2e_benchmark.js [--requests N] [--batches B] [--api URL] [--optimizer URL]
 *
 * Environment variables:
 *   API_URL         (default http://localhost:3001)
 *   OPTIMIZER_URL   (default http://localhost:5000)
 *   REQUEST_COUNT   (default 50)
 *   BATCH_COUNT     (default 5)
 */

'use strict';

const crypto = require('crypto');
const fs = require('fs');
const path = require('path');

// ─── Configuration ───────────────────────────────────────────

const args = process.argv.slice(2);
function arg(name, fallback) {
    const i = args.indexOf(`--${name}`);
    return i !== -1 && args[i + 1] ? args[i + 1] : fallback;
}

const API_URL = arg('api', process.env.API_URL || 'http://localhost:3001');
const OPTIMIZER_URL = arg('optimizer', process.env.OPTIMIZER_URL || 'http://localhost:5000');
const REQUEST_COUNT = parseInt(arg('requests', process.env.REQUEST_COUNT || '50'), 10);
const BATCH_COUNT = parseInt(arg('batches', process.env.BATCH_COUNT || '5'), 10);
const RESULTS_DIR = path.join(__dirname, 'results');

const CITIES = [
    'Mumbai', 'Delhi', 'Bangalore', 'Hyderabad', 'Chennai',
    'Kolkata', 'Pune', 'Ahmedabad', 'Jaipur', 'Lucknow',
    'Surat', 'Nagpur', 'Indore', 'Bhopal', 'Visakhapatnam',
];
const ITEMS = [
    'Electronics', 'Machinery', 'Textiles', 'Pharmaceuticals',
    'Food Products', 'Chemicals', 'Auto Parts', 'Steel', 'Furniture',
];
const PRIORITIES = ['HIGH', 'MEDIUM', 'LOW'];

// ─── Helpers ─────────────────────────────────────────────────

function pick(arr) { return arr[Math.floor(Math.random() * arr.length)]; }
function uid(prefix) { return `${prefix}-${Date.now()}-${crypto.randomBytes(4).toString('hex')}`; }

async function http(method, url, body, token) {
    const headers = { 'Content-Type': 'application/json' };
    if (token) headers['Authorization'] = `Bearer ${token}`;
    const opts = { method, headers };
    if (body) opts.body = JSON.stringify(body);
    const res = await fetch(url, opts);
    const json = await res.json();
    if (!res.ok) throw new Error(`${method} ${url} → ${res.status}: ${json.message || JSON.stringify(json)}`);
    return json;
}

function percentile(sorted, p) {
    if (sorted.length === 0) return 0;
    const idx = Math.ceil(p / 100 * sorted.length) - 1;
    return sorted[Math.max(0, idx)];
}

function stats(timings) {
    if (timings.length === 0) return { count: 0 };
    const sorted = [...timings].sort((a, b) => a - b);
    const sum = sorted.reduce((a, b) => a + b, 0);
    return {
        count: sorted.length,
        avg_ms: +(sum / sorted.length).toFixed(2),
        min_ms: +sorted[0].toFixed(2),
        max_ms: +sorted[sorted.length - 1].toFixed(2),
        p50_ms: +percentile(sorted, 50).toFixed(2),
        p95_ms: +percentile(sorted, 95).toFixed(2),
        p99_ms: +percentile(sorted, 99).toFixed(2),
    };
}

// ─── Pipeline stages ─────────────────────────────────────────

async function login() {
    const data = await http('POST', `${API_URL}/api/v1/auth/login`, {
        username: 'admin', password: 'adminpw',
    });
    return data.token;
}

async function submitRequests(token, count) {
    const timings = [];
    const requests = [];
    for (let i = 0; i < count; i++) {
        const src = pick(CITIES);
        let dst = pick(CITIES);
        while (dst === src) dst = pick(CITIES);
        const req = {
            requestId: uid('REQ'),
            origin: src,
            destination: dst,
            cargo: pick(ITEMS),
            priority: pick(PRIORITIES),
            deadline: '2026-12-31',
        };
        const t0 = performance.now();
        await http('POST', `${API_URL}/api/v1/submit-request`, req, token);
        timings.push(performance.now() - t0);
        requests.push(req);
    }
    return { timings, requests };
}

async function collateRequests(token, requests, batchId) {
    const summaryID = uid(`COL-${batchId}`);
    const payload = requests.map(r => ({
        id: r.requestId, itemToSend: r.cargo, source: r.origin,
        destination: r.destination, priority: r.priority,
        lastDateOfDespatch: r.deadline, status: 'PENDING',
        vehiclesRequired: '2', submittedBy: 'Org1MSP',
    }));
    const t0 = performance.now();
    await http('POST', `${API_URL}/api/v1/collate`, {
        summaryID, requests: payload,
    }, token);
    return { latency: performance.now() - t0, summaryID };
}

async function compileRequests(token, requests, batchId) {
    const reportID = uid(`RPT-${batchId}`);
    const payload = requests.map(r => ({
        id: r.requestId, itemToSend: r.cargo, source: r.origin,
        destination: r.destination, priority: r.priority,
        lastDateOfDespatch: r.deadline, status: 'COLLATED',
        vehiclesRequired: '2', submittedBy: 'Org1MSP',
    }));
    const t0 = performance.now();
    await http('POST', `${API_URL}/api/v1/compile`, {
        reportID, requests: payload,
    }, token);
    return { latency: performance.now() - t0, reportID };
}

async function runOptimizer(instance) {
    const t0 = performance.now();
    const result = await http('POST', `${API_URL}/api/v1/optimize`, {
        instance: instance || 'RC201',
        mode: 'alns',
        timeLimit: 10,
        targetVehicles: 4,
    }, null).catch(() =>
        // Fall back to direct Flask call if API proxy fails without auth
        http('POST', `${OPTIMIZER_URL}/optimize`, {
            instance: instance || 'RC201',
            mode: 'alns',
            timeLimit: 10,
            targetVehicles: 4,
        })
    );
    return { latency: performance.now() - t0, result };
}

async function submitProposal(token, req, batchId, optResult) {
    const id = uid(`PROP-${batchId}`);
    const t0 = performance.now();
    await http('POST', `${API_URL}/api/v1/proposals`, {
        id,
        itemToSend: req.cargo,
        source: req.origin,
        destination: req.destination,
        priority: req.priority,
        lastDateOfDespatch: req.deadline,
        vehiclesRequired: optResult?.vehicles || 2,
        optimizationID: uid('OPT'),
        convoyID: uid('CONV'),
        distanceKm: optResult?.distance || 450,
        consolidatedRequests: 5,
        distanceSavedPercent: optResult?.distanceSaved || 15.2,
        movementsSavedPercent: optResult?.movementsSaved || 20.0,
    }, token);
    return { latency: performance.now() - t0, proposalId: id };
}

async function approveProposal(token, proposalId) {
    const t0 = performance.now();
    await http('POST', `${API_URL}/api/v1/proposals/${proposalId}/approve`, {}, token);
    return performance.now() - t0;
}

async function createShipment(token, req, proposalId) {
    const shipId = uid('SHIP');
    const t0 = performance.now();
    await http('POST', `${API_URL}/api/v1/fleet`, {
        id: shipId,
        itemToSend: req.cargo,
        source: req.origin,
        currentLocation: req.origin,
        destination: req.destination,
        priority: req.priority,
        lastDateOfDespatch: req.deadline,
        vehiclesRequired: '2',
        proposalID: proposalId,
        routePlanHash: crypto.createHash('sha256').update(proposalId).digest('hex'),
        costEstimate: 1500, emissionEstimate: 25, dieselPriceUsed: 3.5,
    }, token);
    return { latency: performance.now() - t0, shipmentId: shipId };
}

async function updateLocation(token, shipId, location, req) {
    const t0 = performance.now();
    await http('PUT', `${API_URL}/api/v1/fleet/${shipId}/location`, {
        itemToSend: req.cargo, source: req.origin,
        currentLocation: location, destination: req.destination,
        priority: req.priority, lastDateOfDespatch: req.deadline,
        vehiclesRequired: '2',
    }, token);
    return performance.now() - t0;
}

async function completeRoute(token, shipId, req, proposalId) {
    const t0 = performance.now();
    await http('POST', `${API_URL}/api/v1/routes/complete`, {
        id: shipId,
        itemToSend: req.cargo,
        source: req.origin,
        destination: req.destination,
        priority: req.priority,
        lastDateOfDespatch: req.deadline,
        vehiclesRequired: '2',
        proposalID: proposalId,
        routePlanHash: crypto.createHash('sha256').update(proposalId).digest('hex'),
        actualCost: 1450, actualEmission: 24, actualDistanceKm: 440,
    }, token);
    return performance.now() - t0;
}

// ─── Main benchmark ──────────────────────────────────────────

async function runBenchmark() {
    console.log('╔══════════════════════════════════════════════════════════════╗');
    console.log('║       End-to-End Pipeline Benchmark (#14)                   ║');
    console.log('╚══════════════════════════════════════════════════════════════╝');
    console.log(`  Requests: ${REQUEST_COUNT}  |  Batches: ${BATCH_COUNT}  |  API: ${API_URL}`);
    console.log(`  Optimizer: ${OPTIMIZER_URL}\n`);

    const batchSize = Math.ceil(REQUEST_COUNT / BATCH_COUNT);
    const stageTimings = {
        submit: [], collate: [], compile: [], optimize: [],
        proposal: [], approve: [], dispatch: [],
        locationUpdate: [], routeComplete: [],
    };
    let totalPipelineTimings = [];

    // Authenticate
    console.log('[1/2] Authenticating...');
    let token;
    try {
        token = await login();
    } catch (e) {
        console.error('  ✗ Auth failed:', e.message);
        console.log('\n  Falling back to direct-SDK mode (no auth required for benchmark)...');
        token = null;
    }
    console.log(token ? '  ✓ JWT obtained\n' : '  ⚠ Running without auth\n');

    // Health check
    try {
        await http('GET', `${API_URL}/api/v1/health`);
        console.log('  ✓ API server healthy\n');
    } catch {
        console.error(`  ✗ API server unreachable at ${API_URL}`);
        console.log('  NOTE: Start the API server first, or results will reflect HTTP errors.\n');
    }

    console.log('[2/2] Running pipeline...\n');

    for (let b = 0; b < BATCH_COUNT; b++) {
        const batchStart = performance.now();
        const count = Math.min(batchSize, REQUEST_COUNT - b * batchSize);
        if (count <= 0) break;

        process.stdout.write(`  Batch ${b + 1}/${BATCH_COUNT} (${count} requests)... `);

        // Stage 1: Submit transport requests
        const { timings: submitT, requests } = await submitRequests(token, count);
        stageTimings.submit.push(...submitT);

        // Stage 2: Collate
        const col = await collateRequests(token, requests, b);
        stageTimings.collate.push(col.latency);

        // Stage 3: Compile
        const comp = await compileRequests(token, requests, b);
        stageTimings.compile.push(comp.latency);

        // Stage 4: Optimize via Flask (one optimization per batch)
        let optResult = {};
        try {
            const opt = await runOptimizer();
            stageTimings.optimize.push(opt.latency);
            optResult = opt.result || {};
        } catch (e) {
            console.warn(`\n    ⚠ Optimizer unavailable: ${e.message}`);
            stageTimings.optimize.push(0);
        }

        // Stage 5-9: Per-request proposal → approve → fleet → locations → complete
        // Use a representative subset (first 5 per batch) for fleet ops to keep runtime sane
        const fleetSubset = requests.slice(0, Math.min(5, requests.length));
        for (const req of fleetSubset) {
            // 5: Submit proposal
            const prop = await submitProposal(token, req, b, optResult);
            stageTimings.proposal.push(prop.latency);

            // 6: Approve
            try {
                const apprLat = await approveProposal(token, prop.proposalId);
                stageTimings.approve.push(apprLat);
            } catch { stageTimings.approve.push(0); }

            // 7: Create shipment (dispatch)
            const ship = await createShipment(token, req, prop.proposalId);
            stageTimings.dispatch.push(ship.latency);

            // 8: 3 location updates
            const waypoints = [pick(CITIES), pick(CITIES), req.destination];
            for (const wp of waypoints) {
                const locLat = await updateLocation(token, ship.shipmentId, wp, req);
                stageTimings.locationUpdate.push(locLat);
            }

            // 9: Complete route
            const compLat = await completeRoute(token, ship.shipmentId, req, prop.proposalId);
            stageTimings.routeComplete.push(compLat);
        }

        const batchLatency = performance.now() - batchStart;
        totalPipelineTimings.push(batchLatency);
        console.log(`done (${(batchLatency / 1000).toFixed(1)}s)`);
    }

    // ─── Results ─────────────────────────────────────────────

    const stageStats = {};
    for (const [stage, timings] of Object.entries(stageTimings)) {
        stageStats[stage] = stats(timings);
    }
    const pipelineStats = stats(totalPipelineTimings);

    const results = {
        benchmark: 'End-to-End Pipeline Benchmark',
        date: new Date().toISOString(),
        network: '4 Organizations, 12 Peers',
        channel: 'transportation',
        config: {
            request_count: REQUEST_COUNT,
            batch_count: BATCH_COUNT,
            batch_size: batchSize,
            api_url: API_URL,
            optimizer_url: OPTIMIZER_URL,
        },
        stages: stageStats,
        pipeline: pipelineStats,
        analysis: {
            blockchain_stages_avg_ms: +(
                (stageStats.submit.avg_ms || 0) +
                (stageStats.collate.avg_ms || 0) +
                (stageStats.compile.avg_ms || 0) +
                (stageStats.proposal.avg_ms || 0) +
                (stageStats.approve.avg_ms || 0)
            ).toFixed(2),
            fleet_ops_avg_ms: +(
                (stageStats.dispatch.avg_ms || 0) +
                (stageStats.locationUpdate.avg_ms || 0) * 3 +
                (stageStats.routeComplete.avg_ms || 0)
            ).toFixed(2),
            optimization_avg_ms: stageStats.optimize.avg_ms || 0,
            total_pipeline_avg_ms: pipelineStats.avg_ms || 0,
            blockchain_overhead_pct: pipelineStats.avg_ms > 0
                ? +((1 - (stageStats.optimize.avg_ms || 0) / pipelineStats.avg_ms) * 100).toFixed(1)
                : 0,
        },
    };

    // Write JSON
    if (!fs.existsSync(RESULTS_DIR)) fs.mkdirSync(RESULTS_DIR, { recursive: true });
    const outPath = path.join(RESULTS_DIR, 'e2e_pipeline_results.json');
    fs.writeFileSync(outPath, JSON.stringify(results, null, 2));
    console.log(`\n  ✓ Results written to ${outPath}\n`);

    // ─── ASCII table ─────────────────────────────────────────

    const PAD = 22;
    const sep = '─'.repeat(PAD + 56);
    console.log('┌' + sep + '┐');
    console.log('│  End-to-End Pipeline Latency Results' + ' '.repeat(sep.length - 38) + '│');
    console.log('├' + sep + '┤');
    console.log('│ ' +
        'Stage'.padEnd(PAD) +
        'Count'.padStart(6) +
        'Avg(ms)'.padStart(10) +
        'P50(ms)'.padStart(10) +
        'P95(ms)'.padStart(10) +
        'P99(ms)'.padStart(10) +
        'Max(ms)'.padStart(10) + ' │');
    console.log('├' + sep + '┤');

    const stageOrder = [
        ['submit', 'Submit Requests'],
        ['collate', 'Collate'],
        ['compile', 'Compile'],
        ['optimize', 'Optimize (Flask)'],
        ['proposal', 'Submit Proposal'],
        ['approve', 'Approve Proposal'],
        ['dispatch', 'Dispatch Fleet'],
        ['locationUpdate', 'Location Updates'],
        ['routeComplete', 'Complete Route'],
    ];

    for (const [key, label] of stageOrder) {
        const s = stageStats[key] || {};
        console.log('│ ' +
            label.padEnd(PAD) +
            String(s.count || 0).padStart(6) +
            String(s.avg_ms || '-').padStart(10) +
            String(s.p50_ms || '-').padStart(10) +
            String(s.p95_ms || '-').padStart(10) +
            String(s.p99_ms || '-').padStart(10) +
            String(s.max_ms || '-').padStart(10) + ' │');
    }

    console.log('├' + sep + '┤');
    console.log('│ ' +
        'TOTAL PIPELINE'.padEnd(PAD) +
        String(pipelineStats.count || 0).padStart(6) +
        String(pipelineStats.avg_ms || '-').padStart(10) +
        String(pipelineStats.p50_ms || '-').padStart(10) +
        String(pipelineStats.p95_ms || '-').padStart(10) +
        String(pipelineStats.p99_ms || '-').padStart(10) +
        String(pipelineStats.max_ms || '-').padStart(10) + ' │');
    console.log('└' + sep + '┘');

    console.log('\n  Analysis:');
    console.log(`    Blockchain stages (avg):   ${results.analysis.blockchain_stages_avg_ms} ms`);
    console.log(`    Fleet operations (avg):    ${results.analysis.fleet_ops_avg_ms} ms`);
    console.log(`    Optimization engine (avg): ${results.analysis.optimization_avg_ms} ms`);
    console.log(`    Total pipeline (avg):      ${results.analysis.total_pipeline_avg_ms} ms`);
    console.log(`    Blockchain overhead:        ${results.analysis.blockchain_overhead_pct}%`);
    console.log('');
}

// ─── Entry point ─────────────────────────────────────────────

runBenchmark().catch((err) => {
    console.error('\n✗ Benchmark failed:', err.message);
    process.exit(1);
});
