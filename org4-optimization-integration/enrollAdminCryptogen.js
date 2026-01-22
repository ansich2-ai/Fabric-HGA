#!/usr/bin/env node
'use strict';

const FabricCAServices = require('fabric-ca-client');
const { Wallets } = require('fabric-network');
const fs = require('fs');
const path = require('path');

async function main() {
    try {
        console.log('\n========================================');
        console.log('ENROLLING ORG4 ADMIN (CRYPTOGEN)');
        console.log('========================================\n');

        // Wallet path
        const walletPath = path.join(process.cwd(), 'wallet');
        const wallet = await Wallets.newFileSystemWallet(walletPath);
        console.log(`Wallet path: ${walletPath}`);

        // Check if already enrolled
        const identity = await wallet.get('Org4Admin');
        if (identity) {
            console.log('✅ Org4Admin identity already exists in wallet');
            return;
        }

        // Load credentials from cryptogen
        const credPath = path.join(
            __dirname, 
            '..', 
            'test-network', 
            'organizations', 
            'peerOrganizations', 
            'org4.example.com', 
            'users', 
            'Admin@org4.example.com'
        );

        const certFiles = fs.readdirSync(path.join(credPath, 'msp', 'signcerts'));
        const certificate = fs.readFileSync(
            path.join(credPath, 'msp', 'signcerts', certFiles[0])
        ).toString();
        
        const keyFiles = fs.readdirSync(path.join(credPath, 'msp', 'keystore'));
        const privateKey = fs.readFileSync(
            path.join(credPath, 'msp', 'keystore', keyFiles[0])
        ).toString();

        const x509Identity = {
            credentials: {
                certificate: certificate,
                privateKey: privateKey,
            },
            mspId: 'Org4MSP',
            type: 'X.509',
        };

        await wallet.put('Org4Admin', x509Identity);
        console.log('✅ Successfully enrolled Org4Admin and imported into wallet');

    } catch (error) {
        console.error(`❌ Failed to enroll admin: ${error}`);
        process.exit(1);
    }
}

main();
