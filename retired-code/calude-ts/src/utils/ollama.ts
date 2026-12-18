import { logger } from '@/utils/logger';
import { DSPyConfig } from '@/types';
import { exec } from 'child_process';
import { promisify } from 'util';

const execAsync = promisify(exec);

/**
 * Checks if Ollama is available and running
 */
export async function isOllamaAvailable(): Promise<boolean> {
  try {
    const { stdout } = await execAsync('ollama list');
    logger.debug('Ollama is available', { output: stdout.substring(0, 100) + '...' });
    return true;
  } catch (error) {
    logger.warn('Ollama is not available', { error });
    return false;
  }
}

/**
 * Gets available Ollama models
 */
export async function getAvailableOllamaModels(): Promise<string[]> {
  try {
    const { stdout } = await execAsync('ollama list --format "{{.Name}}"');
    const models = stdout
      .trim()
      .split('\n')
      .filter(Boolean);
    logger.debug('Available Ollama models', { models });
    return models;
  } catch (error) {
    logger.warn('Failed to get Ollama models', { error });
    return [];
  }
}

/**
 * Configures DSPy to use Ollama models
 */
export function configureOllamaDSPyConfig(): DSPyConfig {
  return {
    modelProvider: 'ollama',
    model: process.env.OLLAMA_MODEL || 'qwen3-coder:30b', // Default to the requested model
    temperature: parseFloat(process.env.OLLAMA_TEMPERATURE || '0.7'),
    maxTokens: parseInt(process.env.OLLAMA_MAX_TOKENS || '2000'),
    cacheEnabled: process.env.DSPY_CACHE_ENABLED === 'true',
    cacheTTL: parseInt(process.env.DSPY_CACHE_TTL || '3600'),
  };
}