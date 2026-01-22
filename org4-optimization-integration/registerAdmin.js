#!/usr/bin/env node
'use strict';

/**
 * Register Org4 Admin using existing certificates
 */

const { Wallets } = require('fabric-network');
const fs = require('fs');
const path = require('path');

async function registerOrg4Admin() {
    try {
        console.log('\n========================================');
        console.log('REGISTERING ORG4 ADMIN FROM CERTIFICATES');
        console.log('========================================\n');

        // Paths to Org4 admin certificates
        const credPath = path.join(__dirname, '..', 'test-network', 'organizations', 'peerOrganizations', 'org4.example.com', 'users', 'Admin@org4.example.com', 'msp');
        const certPath = path.join(credPath, 'signcerts');
        const keyPath = path.join(credPath, 'keystore');

        // Read certificate
        const certFiles = fs.readdirSync(certPath);
        const certificate = fs.readFileSync(path.join(certPath, certFiles[0])).toString();

        // Read private key
        const keyFiles = fs.readdirSync(keyPath);
        const privateKey = fs.readFileSync(path.join(keyPath, keyFiles[0])).toString();

        // Create wallet
        const walletPath = path.join(__dirname, 'wallet');
        const wallet = await Wallets.newFileSystemWallet(walletPath);
        console.log(`Wallet path: ${walletPath}`);

        // Check if identity already exists
        const identity = await wallet.get('Org4Admin');
        if (identity) {
            console.log('✅ Org4Admin identity already exists in wallet');
            return;
        }

        // Create identity
        const x509Identity = {
            credentials: {
                certificate: certificate,
                privateKey: privateKey,
            },
            mspId: 'Org4MSP',
            type: 'X.509',
        };

        await wallet.put('Org4Admin', x509Identity);
        console.log('✅ Successfully registered Org4 admin from existing certificates\n');

    } catch (error) {
        console.error(`❌ Failed to register admin: ${error}`);
        process.exit(1);
    }
}

registerOrg4Admin();
