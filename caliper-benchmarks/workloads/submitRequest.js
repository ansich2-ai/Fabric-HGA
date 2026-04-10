'use strict';

const { WorkloadModuleBase } = require('@hyperledger/caliper-core');

/**
 * Workload module for submitting transport requests
 * Tests WRITE operations on the blockchain
 */
class SubmitRequestWorkload extends WorkloadModuleBase {
    constructor() {
        super();
        this.txIndex = 0;
        this.cities = [
            'Delhi', 'Mumbai', 'Kolkata', 'Chennai', 'Bangalore',
            'Hyderabad', 'Ahmedabad', 'Pune', 'Jaipur', 'Lucknow',
            'Kanpur', 'Nagpur', 'Indore', 'Bhopal', 'Patna'
        ];
        this.items = [
            'Military_Equipment', 'Medical_Supplies', 'Food_Rations',
            'Ammunition', 'Fuel', 'Construction_Materials',
            'Communication_Equipment', 'Vehicles', 'Personnel_Gear'
        ];
        this.priorities = ['P0', 'P1', 'P2'];
    }

    async initializeWorkloadModule(workerIndex, totalWorkers, roundIndex, roundArguments, sutAdapter, sutContext) {
        await super.initializeWorkloadModule(workerIndex, totalWorkers, roundIndex, roundArguments, sutAdapter, sutContext);
        this.workerIndex = workerIndex;
        this.contractId = this.roundArguments.contractId || 'submitrequest';
    }

    async submitTransaction() {
        this.txIndex++;
        
        // Generate unique request ID
        const requestId = `REQ_PERF_${Date.now()}_${this.workerIndex}_${this.txIndex}`;
        
        // Random source and destination (ensure different)
        const sourceIdx = Math.floor(Math.random() * this.cities.length);
        let destIdx = Math.floor(Math.random() * this.cities.length);
        while (destIdx === sourceIdx) {
            destIdx = Math.floor(Math.random() * this.cities.length);
        }
        
        // Random item and priority
        const item = this.items[Math.floor(Math.random() * this.items.length)];
        const priority = this.priorities[Math.floor(Math.random() * this.priorities.length)];
        
        // Random vehicles required (1-5)
        const vehicles = String(Math.floor(Math.random() * 5) + 1);
        
        // Dispatch date (7-30 days from now)
        const daysAhead = Math.floor(Math.random() * 23) + 7;
        const dispatchDate = new Date();
        dispatchDate.setDate(dispatchDate.getDate() + daysAhead);
        const dateStr = dispatchDate.toISOString().split('T')[0];

        const args = {
            contractId: this.contractId,
            contractFunction: 'SubmitTransportRequest',
            contractArguments: [
                requestId,
                item,
                this.cities[sourceIdx],
                this.cities[destIdx],
                priority,
                dateStr,
                vehicles
            ],
            readOnly: false
        };

        await this.sutAdapter.sendRequests(args);
    }
}

function createWorkloadModule() {
    return new SubmitRequestWorkload();
}

module.exports.createWorkloadModule = createWorkloadModule;
