# MCP Tools Setup

This directory contains the setup and configuration for external MCP tools used by gom-jobbar.

## Quick Setup

```bash
cd mcp-tools
npm run setup:all
```

## Individual Tool Setup

### LinkedIn Scraper
```bash
npm run setup:linkedin
cd linkedin-scraper
pip install -r requirements.txt
```

### Resume Matcher
```bash
npm run setup:resume-matcher
cd resume-matcher
pip install -r requirements.txt
# Follow Resume-Matcher setup instructions
```

### Reactive Resume
```bash
npm run setup:reactive-resume
cd reactive-resume
docker-compose up -d
# Or follow manual setup instructions
```

### AIHawk Job Applier
```bash
npm run setup:aihawk
cd aihawk
pip install -r requirements.txt
# Configure with your LinkedIn credentials
```

## Configuration

Each tool requires specific configuration:

1. **LinkedIn Scraper**: Set up browser automation
2. **Resume-Matcher**: Configure NLP models and dependencies
3. **Reactive Resume**: Set up database and file storage
4. **AIHawk**: Configure LinkedIn credentials and automation settings

See individual tool documentation for detailed setup instructions.

## Environment Variables

Set these in your main `.env` file:

```bash
# LinkedIn Scraper
LINKEDIN_SCRAPER_CONFIG={}

# Resume Matcher
RESUME_MATCHER_URL=http://localhost:8000

# Reactive Resume
REACTIVE_RESUME_URL=http://localhost:3001
REACTIVE_RESUME_API_KEY=your_api_key

# AIHawk
AIHAWK_PATH=./mcp-tools/aihawk
AIHAWK_CONFIG={}
```

## Troubleshooting

- Ensure Python 3.8+ is installed for Python-based tools
- Check Docker is running for Reactive Resume
- Verify API endpoints are accessible
- Review individual tool logs for specific errors