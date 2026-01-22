# Frontend Setup Guide

Complete guide to set up and run the transportation optimization frontend.

## Prerequisites

- Node.js 18+ and npm
- Backend API running
- Git

## Quick Start

```bash
# Navigate to frontend directory
cd frontend

# Install dependencies
npm install

# Start development server
npm start
```

The frontend will open at http://localhost:3000

## Environment Configuration

Create a `.env` file in the `frontend` directory:

```env
REACT_APP_API_URL=http://localhost:3001
```

## Available Pages

### 1. Dashboard (/)
- System statistics overview
- Total requests, collations, reports, and proposals
- Quick action buttons

### 2. Submit Request (/submit)
- Form to create new transportation requests
- Auto-generate request IDs
- Select organization, priority, deadline
- Specify origin, destination, and cargo

### 3. Requests List (/requests)
- View all submitted requests
- Filter by organization, priority, status
- See request details

### 4. Collations List (/collations)
- View grouped requests
- See which requests are being processed together

### 5. Reports List (/reports)
- View compiled route options
- Check resource availability
- See route alternatives

### 6. Proposals List (/proposals)
- View AI-optimized routes
- See optimization scores
- Compare costs and distances

### 7. Proposal Detail (/proposals/:id)
- Detailed view of optimized routes
- Vehicle assignments
- Route visualization
- Cost breakdown

## Development

```bash
# Run development server
npm start

# Build for production
npm run build

# Run tests
npm test

# Fix linting issues
npm run lint --fix
```

## Production Build

```bash
# Create optimized build
npm run build

# Test production build locally
npx serve -s build -l 3000
```

## Docker Deployment

```bash
# Build Docker image
docker build -t transportation-frontend .

# Run container
docker run -p 3000:3000 -e REACT_APP_API_URL=http://localhost:3001 transportation-frontend
```

## Troubleshooting

### Port Already in Use
```bash
# Kill process on port 3000
npx kill-port 3000

# Or use different port
PORT=3001 npm start
```

### API Connection Issues
1. Check backend is running on port 3001
2. Verify CORS is enabled in backend
3. Check network tab in browser DevTools
4. Verify environment variable: `echo $REACT_APP_API_URL`

### Build Errors
```bash
# Clear cache and reinstall
rm -rf node_modules package-lock.json
npm install

# Clear npm cache
npm cache clean --force
```

## Project Structure

```
frontend/
├── public/              # Static files
├── src/
│   ├── api/            # API client
│   │   └── blockchain.ts
│   ├── pages/          # Page components
│   │   ├── Dashboard.tsx
│   │   ├── SubmitRequest.tsx
│   │   ├── RequestsList.tsx
│   │   ├── CollationsList.tsx
│   │   ├── ReportsList.tsx
│   │   ├── ProposalsList.tsx
│   │   └── ProposalDetail.tsx
│   ├── App.tsx         # Main app
│   ├── App.css         # Global styles
│   └── index.tsx       # Entry point
├── package.json
└── tsconfig.json
```

## Features

✅ Responsive design - Works on desktop, tablet, and mobile
✅ TypeScript - Type-safe code
✅ Modern UI - Clean and intuitive interface
✅ Real-time data - Fetches live blockchain data
✅ Error handling - Graceful error messages
✅ Loading states - User-friendly loading indicators
✅ Form validation - Client-side validation
✅ Routing - Multiple pages with navigation

## Tech Stack

- **React 18** - Modern React with hooks
- **TypeScript** - Static typing
- **React Router v6** - Client-side routing
- **Axios** - HTTP client
- **date-fns** - Date formatting

## Next Steps

1. ✅ Frontend is running on http://localhost:3000
2. Start backend API on http://localhost:3001
3. Ensure Hyperledger Fabric network is running
4. Submit test requests through the UI
5. View optimization results

## Support

For issues or questions:
- Check backend logs
- Verify blockchain network status
- Check browser console for errors
- Review API responses in Network tab
