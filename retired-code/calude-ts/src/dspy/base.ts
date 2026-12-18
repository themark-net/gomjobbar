import { DSPyConfig } from '@/types';
import { logger } from '@/utils/logger';
import { createHash } from 'crypto';
import { db } from '@/db/client';

// DSPy-like module base class for TypeScript
export abstract class DSPyModule<TInput, TOutput> {
  protected config: DSPyConfig;
  protected moduleName: string;

  constructor(config: DSPyConfig, moduleName: string) {
    this.config = config;
    this.moduleName = moduleName;
  }

  abstract execute(input: TInput): Promise<TOutput>;

  protected async executeWithCache(input: TInput): Promise<TOutput> {
    if (!this.config.cacheEnabled) {
      return this.execute(input);
    }

    const inputHash = this.hashInput(input);
    
    // Check cache
    const cached = await db.dSPyCache.findUnique({
      where: { inputHash },
    });

    if (cached && cached.expiresAt > new Date()) {
      logger.debug(`Cache hit for ${this.moduleName}`, { inputHash });
      await db.dSPyCache.update({
        where: { id: cached.id },
        data: { hitCount: { increment: 1 } },
      });
      return JSON.parse(cached.output) as TOutput;
    }

    // Execute and cache
    const result = await this.execute(input);
    
    await db.dSPyCache.upsert({
      where: { inputHash },
      update: {
        output: JSON.stringify(result),
        expiresAt: new Date(Date.now() + this.config.cacheTTL * 1000),
        hitCount: { increment: 1 },
      },
      create: {
        inputHash,
        module: this.moduleName,
        output: JSON.stringify(result),
        expiresAt: new Date(Date.now() + this.config.cacheTTL * 1000),
      },
    });

    logger.debug(`Cache miss for ${this.moduleName}`, { inputHash });
    return result;
  }

  private hashInput(input: TInput): string {
    const inputString = JSON.stringify(input, Object.keys(input as any).sort());
    return createHash('sha256').update(`${this.moduleName}:${inputString}`).digest('hex');
  }

  protected async callLLM(prompt: string, systemPrompt?: string): Promise<string> {
    const { modelProvider, model, temperature, maxTokens } = this.config;

    try {
      // Always read current environment variables to ensure latest configuration
      const claudeApiKey = process.env.CLAUDE_API_KEY;
      const geminiApiKey = process.env.GEMINI_API_KEY;

      if (modelProvider === 'claude') {
        const { Anthropic } = await import('@anthropic-ai/sdk');
        const client = new Anthropic({
          apiKey: claudeApiKey,
        });

        const response = await client.messages.create({
          model: model,
          max_tokens: maxTokens || 4000,
          temperature: temperature,
          system: systemPrompt,
          messages: [{ role: 'user', content: prompt }],
        });

        return response.content[0].type === 'text' ? response.content[0].text : '';
      } else if (modelProvider === 'gemini') {
        const { GoogleGenerativeAI } = await import('@google/generative-ai');
        const genAI = new GoogleGenerativeAI(geminiApiKey!);
        const geminiModel = genAI.getGenerativeModel({ model: model });

        const fullPrompt = systemPrompt ? `${systemPrompt}\n\n${prompt}` : prompt;
        const result = await geminiModel.generateContent(fullPrompt);
        
        return result.response.text();
      } else if (modelProvider === 'ollama') {
        // Ollama implementation
        const { Ollama } = await import('ollama');
        const ollama = new Ollama({
          host: process.env.OLLAMA_HOST || 'http://localhost:11434',
        });

        const response = await ollama.generate({
          model: model,
          prompt: prompt,
          system: systemPrompt,
          options: {
            temperature: temperature,
            num_predict: maxTokens,
          },
        });

        return response.response;
      }

      throw new Error(`Unsupported model provider: ${modelProvider}`);
    } catch (error) {
      logger.error(`LLM call failed for ${this.moduleName}`, { error, modelProvider, model });
      throw error;
    }
  }
}