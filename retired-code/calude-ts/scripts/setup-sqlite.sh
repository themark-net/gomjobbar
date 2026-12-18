#!/bin/bash

# SQLite setup script for gom-jobbar
set -e

echo "Setting up SQLite database..."

# Create data directory if it doesn't exist
mkdir -p data

# Set DATABASE_URL if not already set
if [ -z "$DATABASE_URL" ]; then
  export DATABASE_URL="file:./data/gom_jobbar.db"
fi

echo "Database location: $DATABASE_URL"

# Generate Prisma client
echo "Generating Prisma client..."
npx prisma generate

# Create and migrate database
echo "Creating database and running migrations..."
npx prisma db push

echo "SQLite database setup complete!"
echo "Database file: ./data/gom_jobbar.db"
echo "You can now start the application with: npm run dev"