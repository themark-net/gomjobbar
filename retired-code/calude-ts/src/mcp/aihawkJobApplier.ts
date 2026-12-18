import { BaseMCPTool } from './base';
import { MCPResponse } from '@/types';
import { logger } from '@/utils/logger';
import { spawn } from 'child_process';
import { writeFileSync, readFileSync } from 'fs';
import { join } from 'path';

interface AIHawkJobApplierParams {
  action: 'apply' | 'configure' | 'status' | 'stop';
  jobData?: {
    url: string;
    title: string;
    company: string;
    description: string;
  };
  resumePath?: string;
  coverLetter?: string;
  applicationAnswers?: Record<string, string>;
  config?: {
    maxApplications?: number;
    filters?: Record<string, any>;
    preferences?: Record<string, any>;
  };
}

interface AIHawkJobApplierResult {
  status: 'success' | 'failed' | 'running' | 'stopped' | 'configured';
  message: string;
  applicationsSubmitted?: number;
  errors?: string[];
  jobId?: string;
  applicationUrl?: string;
}

export class AIHawkJobApplierTool extends BaseMCPTool {
  name = 'aihawk_job_applier';
  version = '1.0.0';
  description = 'AI Hawk job application automation tool';

  private aihawkPath: string;
  private configPath: string;
  private isRunning: boolean = false;
  private currentProcess: any = null;

  constructor(config: Record<string, any> = {}) {
    super(config);
    this.aihawkPath = config.aihawkPath || process.env.AIHAWK_PATH || './aihawk';
    this.configPath = config.configPath || join(this.aihawkPath, 'config.yaml');
  }

  async execute(params: AIHawkJobApplierParams): Promise<MCPResponse> {
    return this.executeWithRetry(async () => {
      this.validateParams(params, ['action']);

      const { action } = params;

      try {
        let result: AIHawkJobApplierResult;

        switch (action) {
          case 'apply':
            result = await this.applyToJob(params);
            break;
          case 'configure':
            result = await this.configureAIHawk(params.config || {});
            break;
          case 'status':
            result = await this.getStatus();
            break;
          case 'stop':
            result = await this.stopApplication();
            break;
          default:
            return this.createErrorResponse(`Unsupported action: ${action}`);
        }

        return this.createSuccessResponse(result, { action });
      } catch (error) {
        logger.error('AIHawk operation failed', { 
          error: error instanceof Error ? error.message : String(error),
          action 
        });
        return this.createErrorResponse(`Operation failed: ${error instanceof Error ? error.message : String(error)}`);
      }
    });
  }

  private async applyToJob(params: AIHawkJobApplierParams): Promise<AIHawkJobApplierResult> {
    if (!params.jobData) {
      throw new Error('Job data is required for application');
    }

    const { jobData, resumePath, coverLetter, applicationAnswers } = params;

    // Prepare application data
    const applicationData = {
      job: jobData,
      resume: resumePath,
      coverLetter,
      customAnswers: applicationAnswers || {},
      timestamp: new Date().toISOString(),
    };

    // Write application data to temporary file for AIHawk to process
    const tempApplicationFile = join(this.aihawkPath, 'temp_application.json');
    writeFileSync(tempApplicationFile, JSON.stringify(applicationData, null, 2));

    try {
      // Run AIHawk application script
      const result = await this.runAIHawkCommand(['apply', '--job-file', tempApplicationFile]);
      
      logger.info('Job application submitted via AIHawk', {
        jobTitle: jobData.title,
        company: jobData.company,
        success: result.success,
      });

      return {
        status: result.success ? 'success' : 'failed',
        message: result.success ? 'Application submitted successfully' : 'Application failed',
        jobId: jobData.url,
        applicationUrl: result.applicationUrl,
        errors: result.errors,
      };
    } catch (error) {
      throw new Error(`AIHawk application failed: ${error instanceof Error ? error.message : String(error)}`);
    }
  }

  private async configureAIHawk(config: Record<string, any>): Promise<AIHawkJobApplierResult> {
    // Create AIHawk configuration
    const aihawkConfig = {
      selenium: {
        browser: 'chrome',
        headless: true,
        timeout: 30,
      },
      linkedin: {
        username: process.env.LINKEDIN_USERNAME,
        password: process.env.LINKEDIN_PASSWORD,
      },
      application: {
        maxApplicationsPerDay: config.maxApplications || 10,
        filters: {
          jobTypes: ['full-time', 'contract'],
          locations: ['Remote', 'United States'],
          experienceLevel: ['mid-level', 'senior'],
          ...config.filters,
        },
        preferences: {
          autoAnswer: true,
          skipCoverLetter: false,
          defaultAnswers: {
            'willing to relocate': 'Yes',
            'authorized to work': 'Yes',
            'require sponsorship': 'No',
            ...config.preferences,
          },
        },
      },
      resume: {
        path: config.resumePath || './resume.pdf',
      },
    };

    // Write configuration file
    const yaml = this.convertToYaml(aihawkConfig);
    writeFileSync(this.configPath, yaml);

    logger.info('AIHawk configuration updated', { configPath: this.configPath });

    return {
      status: 'configured',
      message: 'AIHawk configuration updated successfully',
    };
  }

  private async getStatus(): Promise<AIHawkJobApplierResult> {
    // Check if AIHawk process is running and get status
    const statusFile = join(this.aihawkPath, 'status.json');
    
    try {
      const statusData = JSON.parse(readFileSync(statusFile, 'utf8'));
      
      return {
        status: this.isRunning ? 'running' : 'stopped',
        message: `AIHawk is ${this.isRunning ? 'running' : 'stopped'}`,
        applicationsSubmitted: statusData.applicationsSubmitted || 0,
        errors: statusData.errors || [],
      };
    } catch (error) {
      return {
        status: 'stopped',
        message: 'AIHawk status unavailable',
        applicationsSubmitted: 0,
      };
    }
  }

  private async stopApplication(): Promise<AIHawkJobApplierResult> {
    if (this.currentProcess) {
      this.currentProcess.kill();
      this.currentProcess = null;
    }
    
    this.isRunning = false;
    
    logger.info('AIHawk application process stopped');

    return {
      status: 'stopped',
      message: 'AIHawk application process stopped',
    };
  }

  private async runAIHawkCommand(args: string[]): Promise<any> {
    return new Promise((resolve, reject) => {
      const pythonPath = process.env.PYTHON_PATH || 'python3';
      const scriptPath = join(this.aihawkPath, 'main.py');
      
      this.currentProcess = spawn(pythonPath, [scriptPath, ...args], {
        cwd: this.aihawkPath,
        stdio: ['pipe', 'pipe', 'pipe'],
      });

      this.isRunning = true;
      let stdout = '';
      let stderr = '';

      this.currentProcess.stdout.on('data', (data: Buffer) => {
        stdout += data.toString();
      });

      this.currentProcess.stderr.on('data', (data: Buffer) => {
        stderr += data.toString();
      });

      this.currentProcess.on('close', (code: number) => {
        this.isRunning = false;
        this.currentProcess = null;

        if (code === 0) {
          try {
            // Parse AIHawk output for results
            const result = this.parseAIHawkOutput(stdout);
            resolve(result);
          } catch (error) {
            resolve({
              success: true,
              message: 'Application completed',
              output: stdout,
            });
          }
        } else {
          reject(new Error(`AIHawk process failed with code ${code}: ${stderr}`));
        }
      });

      this.currentProcess.on('error', (error: Error) => {
        this.isRunning = false;
        this.currentProcess = null;
        reject(error);
      });
    });
  }

  private parseAIHawkOutput(output: string): any {
    // Parse AIHawk output to extract application results
    const lines = output.split('\n');
    const result = {
      success: false,
      applicationsSubmitted: 0,
      errors: [] as string[],
      applicationUrl: undefined as string | undefined,
    };

    for (const line of lines) {
      if (line.includes('Application submitted successfully')) {
        result.success = true;
        result.applicationsSubmitted++;
      } else if (line.includes('Application failed')) {
        result.errors.push(line);
      } else if (line.includes('Application URL:')) {
        result.applicationUrl = line.split('Application URL:')[1]?.trim();
      }
    }

    return result;
  }

  private convertToYaml(obj: any): string {
    // Simple YAML conversion - in production, use a proper YAML library
    const yamlLines: string[] = [];
    
    const addObject = (obj: any, indent: string = ''): void => {
      for (const [key, value] of Object.entries(obj)) {
        if (typeof value === 'object' && value !== null && !Array.isArray(value)) {
          yamlLines.push(`${indent}${key}:`);
          addObject(value, indent + '  ');
        } else if (Array.isArray(value)) {
          yamlLines.push(`${indent}${key}:`);
          for (const item of value) {
            yamlLines.push(`${indent}  - ${item}`);
          }
        } else {
          yamlLines.push(`${indent}${key}: ${value}`);
        }
      }
    };

    addObject(obj);
    return yamlLines.join('\n');
  }

  async healthCheck(): Promise<MCPResponse> {
    try {
      // Check if AIHawk directory exists and has required files
      const mainPyExists = require('fs').existsSync(join(this.aihawkPath, 'main.py'));
      
      if (!mainPyExists) {
        return this.createErrorResponse(`AIHawk not found at ${this.aihawkPath}`);
      }

      return this.createSuccessResponse({ 
        status: 'healthy', 
        message: 'AIHawk job applier is ready',
        aihawkPath: this.aihawkPath 
      });
    } catch (error) {
      return this.createErrorResponse(`Health check failed: ${error instanceof Error ? error.message : String(error)}`);
    }
  }
}