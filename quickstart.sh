#!/bin/bash

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Hyperledger Transportation Optimization${NC}"
echo -e "${GREEN}        Quick Start Script             ${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""

# Check prerequisites
echo -e "${YELLOW}Checking prerequisites...${NC}"

if ! command -v docker &> /dev/null; then
    echo -e "${RED}❌ Docker not found. Please install Docker first.${NC}"
    exit 1
fi
echo -e "${GREEN}✅ Docker installed${NC}"

if ! command -v node &> /dev/null; then
    echo -e "${RED}❌ Node.js not found. Please install Node.js 18+${NC}"
    exit 1
fi
echo -e "${GREEN}✅ Node.js installed${NC}"

if ! command -v python3 &> /dev/null; then
    echo -e "${RED}❌ Python3 not found. Please install Python 3.8+${NC}"
    exit 1
fi
echo -e "${GREEN}✅ Python3 installed${NC}"

echo ""
echo -e "${YELLOW}This script requires Hyperledger Fabric binaries (peer, orderer, etc.)${NC}"
echo -e "${YELLOW}Please ensure they are in your PATH or follow DEPLOYMENT.md${NC}"
echo ""

read -p "Do you have Fabric binaries installed? (y/n) " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo -e "${YELLOW}Please run:${NC}"
    echo "curl -sSL https://bit.ly/2ysbOFE | bash -s -- 2.5.14 1.5.13"
    exit 1
fi

# Install Node.js dependencies
echo ""
echo -e "${YELLOW}Installing Node.js dependencies...${NC}"
cd org4-optimization-integration
npm install fabric-network@2.2.20
cd ..
echo -e "${GREEN}✅ Node.js dependencies installed${NC}"

# Install Python dependencies
echo ""
echo -e "${YELLOW}Installing Python dependencies...${NC}"
pip install numpy geopy
echo -e "${GREEN}✅ Python dependencies installed${NC}"

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Setup complete!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "${YELLOW}Next steps:${NC}"
echo ""
echo "1. Copy this project to your Fabric samples directory:"
echo "   cp -r chaincodes/* /path/to/fabric-samples/"
echo "   cp -r test-network-config/* /path/to/fabric-samples/test-network/"
echo ""
echo "2. Follow DEPLOYMENT.md for detailed setup instructions"
echo ""
echo "3. Quick start:"
echo "   cd /path/to/fabric-samples/test-network"
echo "   ./network.sh up"
echo "   ./network.sh createChannel -c transportation"
echo "   ./network.sh deployCC -c transportation -ccn submitrequest -ccp ../chaincodes/submitrequest-chaincode/chaincode-go -ccl go"
echo ""
echo "See README.md for complete documentation"
echo ""
