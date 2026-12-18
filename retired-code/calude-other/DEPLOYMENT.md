# Deployment Guide

This guide covers deploying gom-jobbar in various environments with the lightweight SQLite configuration.

## Quick Start (Minimal Setup)

### Prerequisites
- Node.js 18+ 
- At least one AI API key (Claude or Gemini)

### 1-Minute Setup
```bash
git clone <repository-url>
cd gom-jobbar
npm install
npm run setup:sqlite
npm start
```

That's it! The application will:
- Create a SQLite database at `./data/gom_jobbar.db`
- Start the server on port 8080
- Be ready to accept API requests

## Environment Configuration

### Minimal Configuration
Create a `.env` file with just an AI API key:

```bash
# Required: At least one AI provider
CLAUDE_API_KEY=your_claude_api_key_here
# OR
GEMINI_API_KEY=your_gemini_api_key_here
```

### Complete Configuration
Copy from `.env.example` and customize:

```bash
# Core application
CLAUDE_API_KEY=your_claude_api_key_here
GEMINI_API_KEY=your_gemini_api_key_here
DATABASE_URL=file:./data/gom_jobbar.db

# Server configuration
PORT=8080
NODE_ENV=production

# MCP Tools (optional)
LINKEDIN_SCRAPER_CONFIG={}
REACTIVE_RESUME_URL=http://localhost:3001
AIHAWK_CONFIG={}

# DSPy Settings
DSPY_MODEL_CONFIG={"claude": "claude-3-sonnet-20240229", "gemini": "gemini-pro"}
DSPY_CACHE_ENABLED=true
DSPY_CACHE_TTL=3600

# Redis (optional, for caching)
REDIS_URL=redis://localhost:6379

# Logging
LOG_LEVEL=info
LOG_FILE=logs/app.log
```

## Database Management

### SQLite Database Location
By default, the SQLite database is created at `./data/gom_jobbar.db`.

### Database Commands
```bash
# Set up new database
npm run setup:sqlite

# Reset database (deletes all data)
npm run db:reset

# Run migrations only
npm run db:migrate

# Initialize database (alias for setup:sqlite)
npm run db:init
```

### Database Backup
```bash
# Simple file copy backup
cp data/gom_jobbar.db data/gom_jobbar_backup_$(date +%Y%m%d).db

# Or use SQLite backup command
sqlite3 data/gom_jobbar.db ".backup data/backup.db"
```

### Database Restore
```bash
# Stop the application first
# Then replace the database file
cp data/backup.db data/gom_jobbar.db
# Restart the application
```

## Deployment Scenarios

### 1. Local Development
```bash
npm run dev
```

### 2. Production Server
```bash
# Build the application
npm run build

# Run with production environment
NODE_ENV=production npm start

# Or use deployment script
npm run deploy:prod
```

### 3. Docker Deployment
Create a `Dockerfile`:

```dockerfile
FROM node:18-alpine

WORKDIR /app

# Copy package files
COPY package*.json ./
RUN npm ci --only=production

# Copy application code
COPY . .

# Build application
RUN npm run build

# Create data directory
RUN mkdir -p data

# Set up database
RUN npm run setup:sqlite

# Expose port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:8080/health || exit 1

# Start application
CMD ["npm", "start"]
```

Build and run:
```bash
docker build -t gom-jobbar .
docker run -d \
  -p 8080:8080 \
  -v $(pwd)/data:/app/data \
  -e CLAUDE_API_KEY=your_key_here \
  --name gom-jobbar \
  gom-jobbar
```

### 4. Cloud Deployment (Railway, Render, etc.)

#### Environment Variables
Set in your cloud platform:
- `CLAUDE_API_KEY` or `GEMINI_API_KEY`
- `NODE_ENV=production`
- `PORT` (usually auto-detected)

#### Build Commands
- Build: `npm run build`
- Start: `npm start`

#### Files to Include
- Ensure `data/` directory is created
- Include the `scripts/` directory
- The SQLite database file will be created automatically

### 5. VPS/Server Deployment

#### Using PM2 (Recommended)
```bash
# Install PM2 globally
npm install -g pm2

# Start application with PM2
pm2 start ecosystem.config.js

# Or direct start
pm2 start dist/src/index.js --name gom-jobbar

# Save PM2 configuration
pm2 save

# Set up PM2 to start on boot
pm2 startup
```

Create `ecosystem.config.js`:
```javascript
module.exports = {
  apps: [{
    name: 'gom-jobbar',
    script: 'dist/src/index.js',
    instances: 1,
    exec_mode: 'fork',
    env: {
      NODE_ENV: 'production',
      PORT: 8080
    },
    error_file: './logs/err.log',
    out_file: './logs/out.log',
    log_file: './logs/combined.log',
    time: true
  }]
};
```

#### Using systemd
Create `/etc/systemd/system/gom-jobbar.service`:
```ini
[Unit]
Description=gom-jobbar job application assistant
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/path/to/gom-jobbar
ExecStart=/usr/bin/npm start
Restart=on-failure
RestartSec=10
Environment=NODE_ENV=production
Environment=PORT=8080
EnvironmentFile=/path/to/gom-jobbar/.env

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl enable gom-jobbar
sudo systemctl start gom-jobbar
sudo systemctl status gom-jobbar
```

## Security Considerations

### File Permissions
```bash
# Secure the database file
chmod 600 data/gom_jobbar.db

# Secure environment file
chmod 600 .env

# Secure application directory
chown -R www-data:www-data /path/to/gom-jobbar
```

### Network Security
- Run behind a reverse proxy (nginx, Apache)
- Use HTTPS in production
- Configure firewall to restrict access
- Consider rate limiting

### Environment Variables
- Never commit `.env` to version control
- Use secrets management in cloud environments
- Rotate API keys regularly

## Monitoring and Maintenance

### Health Check
The application provides a health endpoint:
```bash
curl http://localhost:8080/health
```

### Logs
- Application logs: `logs/app.log`
- Error logs: `logs/error.log`
- PM2 logs: `~/.pm2/logs/`

### Database Maintenance
```bash
# Check database size
ls -lh data/gom_jobbar.db

# Vacuum database (optimize space)
sqlite3 data/gom_jobbar.db "VACUUM;"

# Check database integrity
sqlite3 data/gom_jobbar.db "PRAGMA integrity_check;"
```

## Scaling Considerations

### Horizontal Scaling
SQLite is single-writer, so for horizontal scaling you would need to:
1. Use a shared database (PostgreSQL, MySQL)
2. Update the Prisma schema provider
3. Handle database migrations

### Vertical Scaling
- Increase server resources (CPU, RAM)
- Use SSD storage for database
- Enable SQLite WAL mode for better concurrency

### Caching
- Enable Redis for caching DSPy responses
- Use CDN for static assets
- Consider application-level caching

## Troubleshooting

### Common Issues

1. **Database locked error**
   ```bash
   # Check for stale connections
   lsof data/gom_jobbar.db
   # Restart the application
   ```

2. **Permission denied**
   ```bash
   # Check file permissions
   ls -la data/
   # Fix permissions
   chmod 755 data/
   chmod 644 data/gom_jobbar.db
   ```

3. **Port already in use**
   ```bash
   # Find process using port
   lsof -i :8080
   # Kill process or change port
   PORT=8081 npm start
   ```

4. **API key issues**
   ```bash
   # Verify environment variables
   echo $CLAUDE_API_KEY
   # Check logs for authentication errors
   tail -f logs/app.log
   ```

### Performance Tuning

1. **Enable WAL mode** (for better concurrency):
   ```bash
   sqlite3 data/gom_jobbar.db "PRAGMA journal_mode=WAL;"
   ```

2. **Optimize SQLite settings**:
   ```bash
   sqlite3 data/gom_jobbar.db "PRAGMA synchronous=NORMAL;"
   sqlite3 data/gom_jobbar.db "PRAGMA cache_size=10000;"
   ```

3. **Monitor resource usage**:
   ```bash
   # Check memory usage
   free -h
   # Check disk usage
   df -h
   # Check process stats
   top -p $(pgrep -f gom-jobbar)
   ```