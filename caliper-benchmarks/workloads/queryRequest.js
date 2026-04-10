'use strict';

const { WorkloadModuleBase } = require('@hyperledger/caliper-core');

/**
 * Workload module for querying transport requests
 * Tests READ operations on the blockchain
 */
class QueryRequestWorkload extends WorkloadModuleBase {
    constructor() {
        super();
        this.txIndex = 0;
        this.createdRequestIds = [];
    }

    async initializeWorkloadModule(workerIndex, totalWorkers, roundIndex, roundArguments, sutAdapter, sutContext) {
        await super.initializeWorkloadModule(workerIndex, totalWorkers, roundIndex, roundArguments, sutAdapter, sutContext);
        this.workerIndex = workerIndex;
        this.contractId = this.roundArguments.contractId || 'submitrequest';
        
        // Pre-create some requests to query
        if (this.roundArguments.setupRequests) {
            await this.setupTestRequests();
        }
    }

    async setupTestRequests() {
        const cities = ['Delhi', 'Mumbai', 'Kolkata', 'Chennai', 'Bangalore'];
        const items = ['Military_Equipment', 'Medical_Supplies', 'Food_Rations'];
        
        for (let i = 0; i < 10; i++) {
            const requestId = `REQ_QUERY_${this.workerIndex}_${i}`;
            this.createdRequestIds.push(requestId);
            
            const args = {
                contractId: this.contractId,
                contractFunction: 'SubmitTransportRequest',
                contractArguments: [
                    requestId,
                    items[i % 3],
                    cities[i % 5],
                    cities[(i + 1) % 5],
                    'P1',
                    '2026-03-01',
                    '2'
                ],
                readOnly: false
            };
            
            try {
                await this.sutAdapter.sendRequests(args);
            } catch (err) {
                // Request might already exist, continue
            }
        }
    }

    async submitTransaction() {
        this.txIndex++;
        
        // Query all requests (read operation)
        const args = {
            contractId: this.contractId,
            contractFunction: 'GetAllTransportRequests',
            contractArguments: [],
            readOnly: true
        };

        await this.sutAdapter.sendRequests(args);
    }
}

function createWorkloadModule() {
    return new QueryRequestWorkload();
}

module.exports.createWorkloadModule = createWorkloadModule;
