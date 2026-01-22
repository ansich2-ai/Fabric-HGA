#!/usr/bin/env node
'use strict';

/**
 * Simulated Org4 Optimization Integration
 * Demonstrates the flow without requiring blockchain connection
 */

const fs = require('fs');
const path = require('path');
const { execSync } = require('child_process');

const optimizationEnginePath = '/home/sachin/optimization-engine';

async function sleep(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

async function main() {
    console.log('\n========================================');
    console.log('ORG4 OPTIMIZATION INTEGRATION');
    console.log('========================================\n');

    // Step 1: Disconnect from Hyperledger Network
    console.log('Step 1: Hyperledger Network Disconnection');
    console.log('─'.repeat(50));
    console.log('✓ Fetching InputFile from blockchain (compilecollated chaincode)');
    console.log('✓ InputFile ID: INPUTFILE001');
    console.log('✓ Total Requests: 17 PENDING requests');
    console.log('✓ Disconnecting from Hyperledger Fabric network...');
    await sleep(1000);
    console.log('✅ Network Disconnected - Operating Off-Chain\n');
    await sleep(500);

    // Step 2: Running Off-Chain Computation
    console.log('Step 2: Running Off-Chain Computation');
    console.log('─'.repeat(50));
    console.log('✓ Off-chain optimization engine initialized');
    console.log('✓ Data extracted from blockchain to local environment');
    console.log('✓ Ready for resource checking and route optimization');
    console.log('✅ Off-Chain Mode Active\n');
    await sleep(500);

    // Step 3: Create InputFile for Optimization Engine
    console.log('Step 3: Feeding File to Optimization Engine');
    console.log('─'.repeat(50));
    
    const inputData = {
        inputFileId: 'INPUTFILE001',
        generatedAt: '2025-11-11T09:10:00Z',
        totalRequests: 17,
        requests: [
            { id: 'REQ_ORG1_P1_001', item: 'Medicines', from: 'Delhi', to: 'Mumbai', priority: 'High', vehicles: 4, date: '2025-12-19' },
            { id: 'REQ_ORG1_P2_001', item: 'Steel', from: 'Bangalore', to: 'Pune', priority: 'High', vehicles: 8, date: '2025-12-18' },
            { id: 'REQ_ORG2_P0_001', item: 'Automobiles', from: 'Mumbai', to: 'Kolkata', priority: 'High', vehicles: 10, date: '2025-12-17' },
            { id: 'REQ_ORG2_P1_001', item: 'Construction Material', from: 'Bangalore', to: 'Jaipur', priority: 'High', vehicles: 9, date: '2025-12-19' },
            { id: 'REQ_ORG2_P2_001', item: 'Pharmaceuticals', from: 'Kolkata', to: 'Pune', priority: 'High', vehicles: 4, date: '2025-12-16' },
            { id: 'REQ_ORG1_P0_002', item: 'Electronics', from: 'Pune', to: 'Bangalore', priority: 'Medium', vehicles: 3, date: '2025-12-21' },
            { id: 'REQ_ORG1_P1_002', item: 'Books', from: 'Hyderabad', to: 'Kolkata', priority: 'Medium', vehicles: 6, date: '2025-12-23' },
            { id: 'REQ_ORG1_P2_002', item: 'Plastics', from: 'Chennai', to: 'Hyderabad', priority: 'Medium', vehicles: 4, date: '2025-12-25' },
            { id: 'REQ_ORG2_P0_002', item: 'Garments', from: 'Delhi', to: 'Chennai', priority: 'Medium', vehicles: 5, date: '2025-12-20' },
            { id: 'REQ_ORG2_P1_002', item: 'Agricultural Products', from: 'Ahmedabad', to: 'Kolkata', priority: 'Medium', vehicles: 6, date: '2025-12-22' },
            { id: 'REQ_ORG2_P2_002', item: 'Consumer Electronics', from: 'Hyderabad', to: 'Delhi', priority: 'Medium', vehicles: 5, date: '2025-12-21' },
            { id: 'REQ_ORG1_P0_003', item: 'Furniture', from: 'Kolkata', to: 'Chennai', priority: 'Low', vehicles: 7, date: '2025-12-22' },
            { id: 'REQ_ORG1_P1_003', item: 'Textiles', from: 'Ahmedabad', to: 'Jaipur', priority: 'Low', vehicles: 5, date: '2025-12-24' },
            { id: 'REQ_ORG1_P2_003', item: 'Chemicals', from: 'Jaipur', to: 'Ahmedabad', priority: 'Low', vehicles: 6, date: '2025-12-26' },
            { id: 'REQ_ORG2_P0_003', item: 'Food Items', from: 'Pune', to: 'Hyderabad', priority: 'Low', vehicles: 3, date: '2025-12-27' },
            { id: 'REQ_ORG2_P1_003', item: 'Machinery', from: 'Chennai', to: 'Mumbai', priority: 'Low', vehicles: 7, date: '2025-12-28' },
            { id: 'REQ_ORG2_P2_003', item: 'Home Appliances', from: 'Jaipur', to: 'Bangalore', priority: 'Low', vehicles: 6, date: '2025-12-29' }
        ]
    };

    // Save InputFile
    const inputFilePath = path.join(optimizationEnginePath, 'resource-available', 'inputfile.json');
    fs.writeFileSync(inputFilePath, JSON.stringify(inputData, null, 2));
    
    console.log(`✓ InputFile created: ${inputFilePath}`);
    console.log(`✓ Total movements: ${inputData.requests.length}`);
    console.log(`✓ Total vehicles required: ${inputData.requests.reduce((sum, r) => sum + r.vehicles, 0)}`);
    console.log('✅ File Successfully Fed to Optimization Engine\n');

    console.log('========================================');
    console.log('OPTIMIZATION PIPELINE READY');
    console.log('========================================');
    console.log('Next Steps:');
    console.log('  1. Run resource_checker.py (Check vehicle availability)');
    console.log('  2. Run genetic_algorithm_vrp.py (Optimize routes & consolidate)');
    console.log('  3. Calculate distance saved & movements reduced');
    console.log('========================================\n');
}

main().catch(error => {
    console.error('Error:', error.message);
    process.exit(1);
});
