#!/bin/bash

# Production deployment script for gom-jobbar
set -e

echo "Starting production deployment..."

# Create data directory for SQLite if it doesn't exist
mkdir -p data

# Set default DATABASE_URL if not provided
if [ -z "$DATABASE_URL" ]; then
  export DATABASE_URL="file:./data/gom_jobbar.db"
  echo "Using default SQLite database: $DATABASE_URL"
fi

if [ -z "$CLAUDE_API_KEY" ] && [ -z "$GEMINI_API_KEY" ]; then
  echo "Error: At least one AI API key (CLAUDE_API_KEY or GEMINI_API_KEY) is required"
  exit 1
fi

if [ "$NODE_ENV" != "production" ]; then
  echo "Error: NODE_ENV must be set to 'production'"
  exit 1
fi

# Build application
echo "Building application..."
npm run build

# Run database migrations
echo "Running database migrations..."
npx prisma db push

# Run tests to ensure deployment readiness
echo "Running tests..."
npm run test:unit

# Start application
echo "Starting application..."
npm start