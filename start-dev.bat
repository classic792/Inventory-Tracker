@echo off
start "Backend API" cmd /k "cd /d D:\Final_project\Inventory-Tracker\backend && run-backend.bat"
start "Frontend Vite" cmd /k "cd /d D:\Final_project\Inventory-Tracker\frontend && npm run dev"