# CHMMS System Launcher
# This script sets up and runs the CoreSphere HR & Marketing Management System

Write-Host "Setting up CHMMS..." -ForegroundColor Green

# Check if virtual environment exists
if (!(Test-Path ".venv")) {
    Write-Host "Creating virtual environment..." -ForegroundColor Yellow
    python -m venv .venv
}

# Activate virtual environment
Write-Host "Activating virtual environment..." -ForegroundColor Yellow
& .venv\Scripts\Activate.ps1

# Install requirements
Write-Host "Installing dependencies..." -ForegroundColor Yellow
pip install -r requirements.txt

# Run the application
Write-Host "Starting CHMMS server..." -ForegroundColor Green
Write-Host "Open http://127.0.0.1:5000 in your browser" -ForegroundColor Cyan
python app.py