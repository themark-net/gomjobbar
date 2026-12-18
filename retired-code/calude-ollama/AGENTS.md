# AGENTS.md

This file provides guidelines for agentic coding agents operating in this repository.

## Project Overview

gom-jobbar is an intelligent, end-to-end job application assistant that helps users navigate the entire job search process. The system assists with experience definition, job discovery, resume tailoring, automated applications, and interview preparation.

## Core Architecture

### Intelligence Layer: DSPy Framework
- All LLM interactions are managed through DSPy for "programming, not prompting"
- Cost-optimized prompt engineering with support for both Claude and Gemini models
- Key DSPy modules:
  - `ParseLinkedInProfile`: Cleans and structures LinkedIn data
  - `JobFitAssessor`: Provides qualitative job fit scoring
  - `GenerateTargetedResume`: Creates hyper-targeted resumes
  - `ApplicationQuestionAnswerer`: Generates contextual application responses

### Structural Layer: Model-Centric Protocol (MCP)
- External services wrapped as MCP tools for modularity
- Tools include: linkedin_scraper, Resume-Matcher, Reactive-Resume, Jobs_Applier_AI_Agent_AIHawk
- Standard error handling and retry logic across all tools

## Development Commands

### Initial Setup
```bash
# Install dependencies for main application
npm install

# Set up MCP tools (clones external service repositories)
npm run setup:mcp-tools

# Initialize SQLite database
npm run setup:sqlite

# Start development environment
npm run dev
```

### Build and Test
- `npm run build` - Build the application
- `npm run dev` - Start development server
- `npm run dev:frontend` - Start frontend development server
- `npm run dev:full` - Start both backend and frontend development servers
- `npm test` - Run all tests
- `npm run test:unit` - Run unit tests only
- `npm run test:integration` - Run integration tests
- `npm run test:dspy` - Run DSPy module tests
- `npm run lint` - Lint code with ESLint
- `npm run typecheck` - Run TypeScript type checking
- `npm run dspy:optimize` - Optimize DSPy modules

### Running Specific Tests
- For a single unit test file: `npx vitest run tests/unit/specific.test.ts`
- For a specific test by name: `npx vitest run --testNamePattern="MyTestName"`

### Database Management
- `npm run setup:sqlite` - Set up new SQLite database
- `npm run db:reset` - Reset and recreate database
- `npm run db:migrate` - Run database migrations only

## Key Features and Data Flow

### 1. Experience Journal (Central Data Store)
- Single source of truth for user's professional data
- Populated initially from LinkedIn scraper output
- Continuously refined through DSPy modules
- Serves as input for all resume generation

### 2. Job Analysis Pipeline
```
Job Posting → Resume-Matcher (ATS Score) → JobFitAssessor (Fit Score) → Prioritized List
```

### 3. Resume Generation Flow
```
Experience Journal + Job Analysis → GenerateTargetedResume → Reactive-Resume JSON → PDF Output
```

### 4. Application Automation
```
Targeted Resume + Job → AIHawk Agent → ApplicationQuestionAnswerer (for custom questions) → Submitted Application
```

## Environment Configuration

### Required Variables
- `CLAUDE_API_KEY` or `GEMINI_API_KEY` - AI model access
- `USE_OLLAMA=true` - Enable local Ollama models instead of cloud APIs

### Optional Variables
- `DATABASE_URL` - SQLite database path (default: `file:./data/gom_jobbar.db`)
- `REACTIVE_RESUME_URL` - Self-hosted Reactive Resume instance
- `AIHAWK_PATH` - Path to AIHawk installation
- `REDIS_URL` - Redis for caching

## Testing

- Unit tests in `tests/unit/**/*.test.ts`
- Integration tests in `tests/integration/**/*.test.ts`
- All tests run against in-memory SQLite database (`file:./test.db`)
- Mock API keys used for testing: `test-claude-key`, `test-gemini-key`
- Integration tests have 30-second timeout for external service calls

## External Dependencies

### Required Services
1. **SQLite** - Lightweight database (automatically created)
2. **Reactive Resume** - Resume generation (self-hosted)
3. **Resume-Matcher** - ATS scoring (self-hosted or API)
4. **AIHawk** - Application automation (local installation)

### Optional Services
- **Redis** - Caching and performance optimization
- **LinkedIn Scraper** - Job discovery (requires setup)

## Important Gotchas

- The system requires either API keys (Claude or Gemini) or Ollama to be configured
- MCP tools must be set up with `npm run setup:mcp-tools` before tests or development
- Database setup requires `npm run setup:sqlite` before development
- Environment variables must be properly configured in `.env` file before starting the application
- DSPy modules use cache by default when `DSPY_CACHE_ENABLED=true` is set

## Integration Notes

While reviewing related projects like career-ops, some advanced techniques were identified that could inform improvements:
- Pattern analysis for job application trends and blockers
- Structured evaluation systems with multi-dimensional scoring
- Enhanced data management and normalization utilities

## Repository Structure

The codebase follows a modular structure with:
- `src/` - Main application source code
- `src/dspy/` - DSPy modules for LLM interactions
- `src/mcp/` - MCP tool integrations
- `src/routes/` - API endpoints
- `src/services/` - Business logic services
- `src/utils/` - Utility functions and helpers
- `tests/` - Unit and integration tests