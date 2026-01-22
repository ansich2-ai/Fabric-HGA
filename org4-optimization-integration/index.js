#!/usr/bin/env node
'use strict';

/**
 * Org4 Optimization Integration
 * Fetches InputFile from Hyperledger Fabric (Org4) and triggers optimization engine
 */

const { Gateway, Wallets } = require('fabric-network');
const fs = require('fs');
const path = require('path');
const { execSync } = require('child_process');

// Paths
const ccpPath = path.resolve(__dirname, '..', 'test-network', 'organizations', 'peerOrganizations', 'org4.example.com', 'connection-org4.json');
const walletPath = path.join(process.cwd(), 'wallet');
const optimizationEnginePath = '/home/sachin/optimization-engine';

class Org4OptimizationBridge {
    constructor() {
        this.gateway = null;
        this.contract = null;
    }

    async initialize() {
        try {
            console.log('\n========================================');
            console.log('ORG4 OPTIMIZATION INTEGRATION');
            console.log('========================================\n');

            // Load connection profile
            const ccp = JSON.parse(fs.readFileSync(ccpPath, 'utf8'));

            // Create wallet
            const wallet = await Wallets.newFileSystemWallet(walletPath);

            // Check if Org4 admin identity exists
            const identity = await wallet.get('Org4Admin');
            if (!identity) {
                console.log('❌ Org4Admin identity not found in wallet');
                console.log('Please run the enrollment script first');
                return false;
            }

            // Connect to gateway
            this.gateway = new Gateway();
            await this.gateway.connect(ccp, {
                wallet,
                identity: 'Org4Admin',
                discovery: { enabled: false, asLocalhost: true }
            });

            // Get network and contract
            const network = await this.gateway.getNetwork('transportation');
            this.contract = network.getContract('compilecollated');

            console.log('✅ Connected to Hyperledger Fabric as Org4\n');
            return true;
        } catch (error) {
            console.error(`❌ Failed to initialize: ${error}`);
            return false;
        }
    }

    async fetchInputFile(inputFileId) {
        try {
            console.log(`📥 Fetching InputFile: ${inputFileId}...`);
            
            const result = await this.contract.evaluateTransaction('GetCompiledReport', inputFileId);
            const inputFile = JSON.parse(result.toString());

            console.log('✅ InputFile retrieved from blockchain');
            console.log(`   - InputFile ID: ${inputFile.inputFileId}`);
            console.log(`   - Total Requests: ${inputFile.totalRequests}`);
            console.log(`   - Pending: ${inputFile.pendingCount}`);
            console.log(`   - In Transit: ${inputFile.inTransitCount}`);
            console.log(`   - Total Vehicles: ${inputFile.totalVehicles}`);

            return inputFile;
        } catch (error) {
            console.error(`❌ Error fetching InputFile: ${error}`);
            return null;
        }
    }

    async getAllInputFiles() {
        try {
            console.log('📥 Fetching all InputFiles from blockchain...');
            
            const result = await this.contract.evaluateTransaction('GetAllCompiledReports');
            const inputFiles = JSON.parse(result.toString());

            console.log(`✅ Retrieved ${inputFiles.length} InputFile(s) from blockchain\n`);
            
            inputFiles.forEach((file, idx) => {
                console.log(`${idx + 1}. InputFile ID: ${file.inputFileId || file.InputFileID || 'N/A'}`);
                console.log(`   Total Requests: ${file.totalRequests}`);
                console.log(`   Compiled At: ${file.compiledAt}\n`);
            });

            return inputFiles;
        } catch (error) {
            console.error(`❌ Error fetching InputFiles: ${error}`);
            return [];
        }
    }

    prepareOptimizationInput(inputFile) {
        console.log('\n📝 Preparing data for optimization engine...');

        // Extract requests and convert to movements format
        const movements = inputFile.requests.map(req => ({
            id: req.id,
            source: req.source,
            destination: req.destination,
            vehicles_required: parseInt(req.vehiclesRequired) || 0,
            status: 'FEASIBLE'
        }));

        const optimizationInput = {
            timestamp: new Date().toISOString(),
            total_count: movements.length,
            movements: movements
        };

        // Save to resource-available directory
        const outputPath = path.join(optimizationEnginePath, 'resource-available', 'movements_feasible.json');
        fs.writeFileSync(outputPath, JSON.stringify(optimizationInput, null, 4));

        console.log(`✅ Saved ${movements.length} movements to: ${outputPath}\n`);
        return outputPath;
    }

    runResourceChecker() {
        try {
            console.log('🔍 Running Resource Checker...');
            console.log('========================================\n');

            const resourceCheckerPath = path.join(optimizationEnginePath, 'resource-available', 'resource_checker.py');
            const result = execSync(`python3 ${resourceCheckerPath}`, { 
                encoding: 'utf8',
                cwd: path.dirname(resourceCheckerPath)
            });

            console.log(result);
            return true;
        } catch (error) {
            console.error(`❌ Error running resource checker: ${error.message}`);
            return false;
        }
    }

    runGeneticAlgorithm() {
        try {
            console.log('🧬 Running Genetic Algorithm VRP Optimization...');
            console.log('========================================\n');

            const gaPath = path.join(optimizationEnginePath, 'optimized-path', 'genetic_algorithm_vrp.py');
            const result = execSync(`python3 ${gaPath}`, { 
                encoding: 'utf8',
                cwd: path.dirname(gaPath)
            });

            console.log(result);
            return true;
        } catch (error) {
            console.error(`❌ Error running genetic algorithm: ${error.message}`);
            return false;
        }
    }

    getOptimizationResults() {
        try {
            const resultsPath = path.join(optimizationEnginePath, 'optimized-path', 'optimized_routes.json');
            const results = JSON.parse(fs.readFileSync(resultsPath, 'utf8'));

            console.log('\n========================================');
            console.log('OPTIMIZATION RESULTS SUMMARY');
            console.log('========================================\n');

            if (results.optimization_savings) {
                const savings = results.optimization_savings;
                console.log('📊 DISTANCE OPTIMIZATION:');
                console.log(`   Initial Distance:    ${savings.initial_distance_km} km`);
                console.log(`   Optimized Distance:  ${savings.optimized_distance_km} km`);
                console.log(`   Distance Saved:      ${savings.distance_saved_km} km (${savings.distance_saved_percent}%)\n`);

                console.log('🚛 MOVEMENT CONSOLIDATION:');
                console.log(`   Initial Movements:   ${savings.initial_movements}`);
                console.log(`   Final Movements:     ${savings.final_movements}`);
                console.log(`   Movements Saved:     ${savings.movements_saved} (${savings.movements_saved_percent}%)\n`);
            }

            if (results.convoy_consolidation) {
                const convoy = results.convoy_consolidation;
                console.log('🚚 CONVOY CONSOLIDATION:');
                console.log(`   Total Convoys:       ${convoy.total_convoys}`);
                console.log(`   Convoy Movements:    ${convoy.convoy_movements}`);
                console.log(`   Single Movements:    ${convoy.single_movements}`);
                console.log(`   Efficiency Gain:     ${convoy.efficiency_gain_percent}%\n`);
            }

            return results;
        } catch (error) {
            console.error(`❌ Error reading optimization results: ${error.message}`);
            return null;
        }
    }

    async disconnect() {
        if (this.gateway) {
            await this.gateway.disconnect();
            console.log('\n✅ Disconnected from Hyperledger Fabric\n');
        }
    }

    async runFullOptimizationWorkflow(inputFileId = 'INPUTFILE001') {
        try {
            // Initialize connection
            const connected = await this.initialize();
            if (!connected) {
                return;
            }

            // Fetch InputFile from blockchain
            const inputFile = await this.fetchInputFile(inputFileId);
            if (!inputFile) {
                await this.disconnect();
                return;
            }

            // Prepare optimization input
            this.prepareOptimizationInput(inputFile);

            // Run resource checker
            const resourceCheckSuccess = this.runResourceChecker();
            if (!resourceCheckSuccess) {
                await this.disconnect();
                return;
            }

            // Run genetic algorithm
            const optimizationSuccess = this.runGeneticAlgorithm();
            if (!optimizationSuccess) {
                await this.disconnect();
                return;
            }

            // Get and display results
            const results = this.getOptimizationResults();

            console.log('========================================');
            console.log('✅ OPTIMIZATION WORKFLOW COMPLETE');
            console.log('========================================\n');

            await this.disconnect();

            return results;
        } catch (error) {
            console.error(`❌ Workflow error: ${error}`);
            await this.disconnect();
        }
    }
}

// Main execution
async function main() {
    const bridge = new Org4OptimizationBridge();
    
    // Get InputFile ID from command line or use default
    const inputFileId = process.argv[2] || 'INPUTFILE001';
    
    await bridge.runFullOptimizationWorkflow(inputFileId);
}

// Run if called directly
if (require.main === module) {
    main().catch(error => {
        console.error(`Fatal error: ${error}`);
        process.exit(1);
    });
}

module.exports = Org4OptimizationBridge;
