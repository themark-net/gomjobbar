export { BaseMCPTool } from './base';
export { LinkedInScraperTool } from './linkedinScraper';
export { ResumeMatcherTool } from './resumeMatcher';
export { ReactiveResumeTool } from './reactiveResume';
export { AIHawkJobApplierTool } from './aihawkJobApplier';

import { BaseMCPTool } from './base';
import { LinkedInScraperTool } from './linkedinScraper';
import { ResumeMatcherTool } from './resumeMatcher';
import { ReactiveResumeTool } from './reactiveResume';
import { AIHawkJobApplierTool } from './aihawkJobApplier';
import { MCPResponse } from '@/types';
import { logger } from '@/utils/logger';

export interface MCPToolConfig {
  linkedinScraper?: Record<string, any>;
  resumeMatcher?: Record<string, any>;
  reactiveResume?: Record<string, any>;
  aihawkJobApplier?: Record<string, any>;
}

export class MCPToolManager {
  private tools: Map<string, BaseMCPTool> = new Map();

  constructor(config: MCPToolConfig = {}) {
    this.initializeTools(config);
  }

  private initializeTools(config: MCPToolConfig): void {
    // Initialize all MCP tools
    this.tools.set('linkedin_scraper', new LinkedInScraperTool(config.linkedinScraper));
    this.tools.set('resume_matcher', new ResumeMatcherTool(config.resumeMatcher));
    this.tools.set('reactive_resume', new ReactiveResumeTool(config.reactiveResume));
    this.tools.set('aihawk_job_applier', new AIHawkJobApplierTool(config.aihawkJobApplier));

    logger.info('MCP tools initialized', { 
      toolCount: this.tools.size,
      tools: Array.from(this.tools.keys()) 
    });
  }

  async executeTool(toolName: string, params: any): Promise<MCPResponse> {
    const tool = this.tools.get(toolName);
    
    if (!tool) {
      return {
        success: false,
        error: `Tool '${toolName}' not found. Available tools: ${Array.from(this.tools.keys()).join(', ')}`,
      };
    }

    try {
      logger.debug(`Executing MCP tool: ${toolName}`, { params });
      const result = await tool.execute(params);
      
      logger.info(`MCP tool execution completed: ${toolName}`, { 
        success: result.success,
        hasData: !!result.data,
        error: result.error 
      });
      
      return result;
    } catch (error) {
      logger.error(`MCP tool execution failed: ${toolName}`, { 
        error: error instanceof Error ? error.message : String(error),
        params 
      });
      
      return {
        success: false,
        error: `Tool execution failed: ${error instanceof Error ? error.message : String(error)}`,
      };
    }
  }

  async healthCheckAll(): Promise<Record<string, MCPResponse>> {
    const results: Record<string, MCPResponse> = {};
    
    for (const [toolName, tool] of this.tools) {
      try {
        results[toolName] = await tool.healthCheck();
      } catch (error) {
        results[toolName] = {
          success: false,
          error: `Health check failed: ${error instanceof Error ? error.message : String(error)}`,
        };
      }
    }
    
    return results;
  }

  getTool(toolName: string): BaseMCPTool | undefined {
    return this.tools.get(toolName);
  }

  getAvailableTools(): string[] {
    return Array.from(this.tools.keys());
  }

  updateToolConfig(toolName: string, config: Record<string, any>): boolean {
    const tool = this.tools.get(toolName);
    if (!tool) {
      return false;
    }
    
    tool.updateConfig(config);
    logger.info(`Updated configuration for tool: ${toolName}`, { config });
    return true;
  }

  // Convenience methods for specific tools
  async scrapeLinkedInProfile(profileUrl: string): Promise<MCPResponse> {
    return this.executeTool('linkedin_scraper', { profileUrl });
  }

  async searchLinkedInJobs(query: string, maxResults: number = 10): Promise<MCPResponse> {
    return this.executeTool('linkedin_scraper', { jobSearchQuery: query, maxResults });
  }

  async analyzeResume(resumeText: string, jobDescription: string): Promise<MCPResponse> {
    return this.executeTool('resume_matcher', { resumeText, jobDescription });
  }

  async generateResumePDF(resumeData: any, template?: string): Promise<MCPResponse> {
    const createResponse = await this.executeTool('reactive_resume', { 
      action: 'create', 
      resumeData, 
      template 
    });
    
    if (!createResponse.success || !createResponse.data?.id) {
      return createResponse;
    }
    
    return this.executeTool('reactive_resume', { 
      action: 'export', 
      resumeId: createResponse.data.id, 
      format: 'pdf' 
    });
  }

  async applyToJob(jobData: any, resumePath: string, coverLetter?: string): Promise<MCPResponse> {
    return this.executeTool('aihawk_job_applier', {
      action: 'apply',
      jobData,
      resumePath,
      coverLetter,
    });
  }
}