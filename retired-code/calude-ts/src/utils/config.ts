import { AppConfig, DSPyConfig } from '@/types';
import { logger } from './logger';
import dotenv from 'dotenv';
import { isOllamaAvailable, getAvailableOllamaModels, configureOllamaDSPyConfig } from './ollama';

// Load environment variables
dotenv.config();

// Default DSPy configuration
const defaultDSPyConfig: DSPyConfig = {
  modelProvider: 'claude',
  model: 'claude-3-sonnet-20240229',
  temperature: 0.7,
  cacheEnabled: process.env.DSPY_CACHE_ENABLED === 'true',
  cacheTTL: parseInt(process.env.DSPY_CACHE_TTL || '3600'),
};

// Parse DSPy model configuration from environment
function parseDSPyModelConfig(): DSPyConfig {
  try {
    const configString = process.env.DSPY_MODEL_CONFIG;
    if (configString) {
      const parsed = JSON.parse(configString);
      return { ...defaultDSPyConfig, ...parsed };
    }
  } catch (error) {
    logger.warn('Failed to parse DSPY_MODEL_CONFIG, using defaults', { error });
  }
  
  // Check if we should use Ollama
  if (process.env.USE_OLLAMA === 'true' || process.env.MODEL_PROVIDER === 'ollama') {
    return configureOllamaDSPyConfig();
  }
  
  return defaultDSPyConfig;
}

// Application configuration
export const config: AppConfig = {
  port: parseInt(process.env.PORT || '8080'),
  
  database: {
    url: process.env.DATABASE_URL || 'file:./data/gom_jobbar.db',
  },
  
  ai: {
    claude: {
      apiKey: process.env.CLAUDE_API_KEY || '',
    },
    gemini: {
      apiKey: process.env.GEMINI_API_KEY || '',
    },
  },
  
  dspy: parseDSPyModelConfig(),
  
  mcpTools: {
    linkedinScraper: {
      ...(process.env.LINKEDIN_SCRAPER_CONFIG ? JSON.parse(process.env.LINKEDIN_SCRAPER_CONFIG) : {}),
    },
    resumeMatcher: {
      baseUrl: process.env.RESUME_MATCHER_URL || 'http://localhost:8081',
    },
    reactiveResume: {
      baseUrl: process.env.REACTIVE_RESUME_URL || 'http://localhost:8082',
      apiKey: process.env.REACTIVE_RESUME_API_KEY,
    },
    aihawkJobApplier: {
      aihawkPath: process.env.AIHAWK_PATH || './aihawk',
      ...(process.env.AIHAWK_CONFIG ? JSON.parse(process.env.AIHAWK_CONFIG) : {}),
    },
  },
  
  redis: process.env.REDIS_URL ? {
    url: process.env.REDIS_URL,
  } : undefined,
  
  logging: {
    level: process.env.LOG_LEVEL || 'info',
    file: process.env.LOG_FILE,
  },
};

// Validate required configuration
export function validateConfig(): void {
  const errors: string[] = [];
  
  // Check if either API key is available or Ollama is enabled
  const isOllamaEnabled = process.env.USE_OLLAMA === 'true' || process.env.MODEL_PROVIDER === 'ollama';
  
  if (!isOllamaEnabled && !config.ai.claude.apiKey && !config.ai.gemini.apiKey) {
    errors.push('At least one AI API key (CLAUDE_API_KEY or GEMINI_API_KEY) is required, or USE_OLLAMA=true must be set');
  }
  
  // DATABASE_URL is optional for SQLite (has default value)
  
  if (errors.length > 0) {
    logger.error('Configuration validation failed', { errors });
    throw new Error(`Configuration errors: ${errors.join(', ')}`);
  }
  
  logger.info('Configuration validated successfully', {
    port: config.port,
    databaseConfigured: !!config.database.url,
    claudeConfigured: !!config.ai.claude.apiKey,
    geminiConfigured: !!config.ai.gemini.apiKey,
    ollamaConfigured: isOllamaEnabled,
    redisConfigured: !!config.redis,
  });
}