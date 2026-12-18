import { MCPTool, MCPResponse } from '@/types';
import { logger } from '@/utils/logger';

export abstract class BaseMCPTool implements MCPTool {
  abstract name: string;
  abstract version: string;
  abstract description: string;

  protected config: Record<string, any>;
  private retryAttempts: number = 3;
  private retryDelay: number = 1000; // 1 second

  constructor(config: Record<string, any> = {}) {
    this.config = config;
  }

  abstract execute(params: any): Promise<MCPResponse>;

  protected async executeWithRetry(operation: () => Promise<MCPResponse>): Promise<MCPResponse> {
    let lastError: Error | null = null;

    for (let attempt = 1; attempt <= this.retryAttempts; attempt++) {
      try {
        const result = await operation();
        if (result.success) {
          return result;
        }
        
        // If operation returns unsuccessful but doesn't throw, consider it a final failure
        if (attempt === this.retryAttempts) {
          return result;
        }
      } catch (error) {
        lastError = error as Error;
        logger.warn(`MCP tool ${this.name} attempt ${attempt} failed`, { 
          error: error instanceof Error ? error.message : String(error),
          attempt,
          maxAttempts: this.retryAttempts 
        });

        if (attempt < this.retryAttempts) {
          await this.delay(this.retryDelay * attempt); // Exponential backoff
        }
      }
    }

    // All retries failed
    const errorMessage = lastError?.message || 'Unknown error occurred';
    logger.error(`MCP tool ${this.name} failed after ${this.retryAttempts} attempts`, { error: errorMessage });
    
    return {
      success: false,
      error: `Failed after ${this.retryAttempts} attempts: ${errorMessage}`,
    };
  }

  protected async delay(ms: number): Promise<void> {
    return new Promise(resolve => setTimeout(resolve, ms));
  }

  protected validateParams(params: any, requiredFields: string[]): void {
    for (const field of requiredFields) {
      if (!(field in params) || params[field] === undefined || params[field] === null) {
        throw new Error(`Missing required parameter: ${field}`);
      }
    }
  }

  protected createSuccessResponse(data: any, metadata?: Record<string, any>): MCPResponse {
    return {
      success: true,
      data,
      metadata,
    };
  }

  protected createErrorResponse(error: string, metadata?: Record<string, any>): MCPResponse {
    return {
      success: false,
      error,
      metadata,
    };
  }

  // Health check method
  async healthCheck(): Promise<MCPResponse> {
    try {
      // Basic connectivity test - override in specific tools if needed
      return this.createSuccessResponse({ status: 'healthy', tool: this.name });
    } catch (error) {
      return this.createErrorResponse(`Health check failed: ${error instanceof Error ? error.message : String(error)}`);
    }
  }

  // Configuration methods
  updateConfig(newConfig: Partial<Record<string, any>>): void {
    this.config = { ...this.config, ...newConfig };
  }

  getConfig(): Record<string, any> {
    return { ...this.config };
  }
}