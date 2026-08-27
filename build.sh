#!/usr/bin/env bash
# Build script for Render deployment
set -o errexit

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# Build React frontend
if [ -d "frontend" ]; then
    echo "Building React frontend..."
    cd frontend
    npm install
    npm run build
    cd ..
fi

# Collect static files
python manage.py collectstatic --no-input

# Run database migrations
python manage.py migrate
