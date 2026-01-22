#!/usr/bin/env node
'use strict';

/**
 * Enrollment script for Org4 Admin
 * Creates identity in wallet for connecting to Hyperledger Fabric
 */

const FabricCAServices = require('fabric-ca-client');
const { Wallets } = require('fabric-network');
const fs = require('fs');
const path = require('path');

async function enrollOrg4Admin() {
    try {
        console.log('\n========================================');
        console.log('ENROLLING ORG4 ADMIN');
        console.log('========================================\n');

        // Load connection profile
        const ccpPath = path.resolve(__dirname, '..', 'test-network', 'organizations', 'peerOrganizations', 'org4.example.com', 'connection-org4.json');
        const ccp = JSON.parse(fs.readFileSync(ccpPath, 'utf8'));

        // Get CA info
        const caInfo = ccp.certificateAuthorities['ca.org4.example.com'];
        const caTLSCACerts = caInfo.tlsCACerts.pem;
        const ca = new FabricCAServices(caInfo.url, { trustedRoots: caTLSCACerts, verify: false }, caInfo.caName);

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

        // Enroll admin
        console.log('📝 Enrolling Org4 admin...');
        const enrollment = await ca.enroll({ 
            enrollmentID: 'admin', 
            enrollmentSecret: 'adminpw' 
        });

        const x509Identity = {
            credentials: {
                certificate: enrollment.certificate,
                privateKey: enrollment.key.toBytes(),
            },
            mspId: 'Org4MSP',
            type: 'X.509',
        };

        await wallet.put('Org4Admin', x509Identity);
        console.log('✅ Successfully enrolled Org4 admin and imported to wallet\n');

    } catch (error) {
        console.error(`❌ Failed to enroll admin: ${error}`);
        process.exit(1);
    }
}

enrollOrg4Admin();
