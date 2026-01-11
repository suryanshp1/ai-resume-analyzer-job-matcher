# AI Resume Architect - Frontend

The React + TypeScript web interface for the Smart Resume Analyzer.

## Tech Stack
-   **React 18**: UI Library
-   **TypeScript**: Type safety
-   **Vite**: Build tool and dev server
-   **CSS3**: Custom premium styling with animations

## Features
-   **File Upload**: Supports PDF/DOCX/TXT resumes.
-   **Async Polling**: Polls the backend for analysis status and updates the UI dynamically.
-   **Dynamic Status**: Displays which stage of analysis the agents are currently in.
-   **Auth Testing**: Hidden input for testing JWT Bearer tokens.
-   **Visualizations**: SVG-based confidence score ring.

## Environment Variables

| Variable | Description | Default |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | The URL of the API Gateway | `http://localhost:8000` |

## Getting Started

### 1. Install Dependencies
```bash
npm install
```

### 2. Run Development Server
```bash
npm run dev
```
Access at `http://localhost:5173`

### 3. Build for Production
```bash
npm run build
```
The output will be in `dist/`.

## Deployment
This project includes a `Dockerfile` for containerized deployment.
```bash
docker build -t frontend:latest .
docker run -p 5173:5173 frontend:latest
```
