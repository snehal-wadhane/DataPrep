@echo off
cd /d "%~dp0"
echo Installing frontend dependencies...
npm install
echo Starting Vite dev server on http://localhost:5173
npm run dev
