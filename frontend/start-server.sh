#!/bin/bash

# Frontend Server Script for MindCare AI
# This script starts a local HTTP server to serve the frontend

set -e  # Exit on error

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
PORT=3000
FRONTEND_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo -e "${BLUE}╔════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║     MindCare AI Frontend Server       ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════╝${NC}"
echo ""

# Check if port is already in use
if lsof -Pi :${PORT} -sTCP:LISTEN -t >/dev/null 2>&1 ; then
    echo -e "${YELLOW}⚠️  Port ${PORT} is already in use!${NC}"
    echo -e "${YELLOW}   Attempting to free the port...${NC}"
    
    # Kill the process using the port
    lsof -ti:${PORT} | xargs kill -9 2>/dev/null || true
    sleep 1
    
    if lsof -Pi :${PORT} -sTCP:LISTEN -t >/dev/null 2>&1 ; then
        echo -e "${YELLOW}   Could not free port ${PORT}. Please manually stop the process.${NC}"
        exit 1
    fi
fi

echo -e "${GREEN}✓ Port ${PORT} is available${NC}"
echo ""

# Navigate to frontend directory
cd "${FRONTEND_DIR}"

echo -e "${BLUE}📂 Frontend Directory: ${FRONTEND_DIR}${NC}"
echo -e "${BLUE}🌐 Starting server on port ${PORT}...${NC}"
echo ""

# Start the server
echo -e "${GREEN}╔════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║         Server is Running! 🚀          ║${NC}"
echo -e "${GREEN}╚════════════════════════════════════════╝${NC}"
echo ""
echo -e "${GREEN}📱 Frontend URLs:${NC}"
echo -e "   ${BLUE}Landing Page:${NC}  http://localhost:${PORT}"
echo -e "   ${BLUE}Sign In:${NC}       http://localhost:${PORT}/signin.html"
echo -e "   ${BLUE}Sign Up:${NC}       http://localhost:${PORT}/signup.html"
echo -e "   ${BLUE}Chat:${NC}          http://localhost:${PORT}/chat.html"
echo ""
echo -e "${YELLOW}💡 Tip: Make sure the backend server is also running on port 8000${NC}"
echo -e "${YELLOW}   Backend API: http://localhost:8000${NC}"
echo ""
echo -e "${GREEN}Press Ctrl+C to stop the server${NC}"
echo ""

# Start Python HTTP server
python3 -m http.server ${PORT}
