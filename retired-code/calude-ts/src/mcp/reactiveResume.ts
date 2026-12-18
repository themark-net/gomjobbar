import { BaseMCPTool } from './base';
import { MCPResponse } from '@/types';
import { logger } from '@/utils/logger';
import axios from 'axios';

interface ReactiveResumeParams {
  action: 'create' | 'update' | 'export' | 'list';
  resumeData?: any; // Reactive Resume JSON format
  resumeId?: string;
  format?: 'pdf' | 'html' | 'json';
  template?: string;
}

interface ReactiveResumeResult {
  id?: string;
  url?: string;
  downloadUrl?: string;
  data?: any;
  message?: string;
}

export class ReactiveResumeTool extends BaseMCPTool {
  name = 'reactive_resume';
  version = '1.0.0';
  description = 'Reactive Resume API integration for resume generation';

  private baseUrl: string;
  private apiKey?: string;

  constructor(config: Record<string, any> = {}) {
    super(config);
    this.baseUrl = config.baseUrl || process.env.REACTIVE_RESUME_URL || 'http://localhost:3001';
    this.apiKey = config.apiKey || process.env.REACTIVE_RESUME_API_KEY;
  }

  async execute(params: ReactiveResumeParams): Promise<MCPResponse> {
    return this.executeWithRetry(async () => {
      this.validateParams(params, ['action']);

      const { action } = params;

      try {
        let result: ReactiveResumeResult;

        switch (action) {
          case 'create':
            result = await this.createResume(params.resumeData, params.template);
            break;
          case 'update':
            result = await this.updateResume(params.resumeId!, params.resumeData);
            break;
          case 'export':
            result = await this.exportResume(params.resumeId!, params.format || 'pdf');
            break;
          case 'list':
            result = await this.listResumes();
            break;
          default:
            return this.createErrorResponse(`Unsupported action: ${action}`);
        }

        return this.createSuccessResponse(result, { action });
      } catch (error) {
        logger.error('Reactive Resume operation failed', { 
          error: error instanceof Error ? error.message : String(error),
          action 
        });
        return this.createErrorResponse(`Operation failed: ${error instanceof Error ? error.message : String(error)}`);
      }
    });
  }

  private async createResume(resumeData: any, template?: string): Promise<ReactiveResumeResult> {
    if (!resumeData) {
      throw new Error('Resume data is required for creation');
    }

    // Convert our format to Reactive Resume format if needed
    const reactiveResumeData = this.convertToReactiveResumeFormat(resumeData);

    const response = await this.makeApiCall('POST', '/api/resumes', {
      ...reactiveResumeData,
      template: template || 'kakashi',
    });

    logger.info('Resume created successfully', { resumeId: response.data.id });

    return {
      id: response.data.id,
      url: `${this.baseUrl}/resume/${response.data.id}`,
      data: response.data,
      message: 'Resume created successfully',
    };
  }

  private async updateResume(resumeId: string, resumeData: any): Promise<ReactiveResumeResult> {
    if (!resumeId) {
      throw new Error('Resume ID is required for update');
    }

    const reactiveResumeData = this.convertToReactiveResumeFormat(resumeData);

    const response = await this.makeApiCall('PATCH', `/api/resumes/${resumeId}`, reactiveResumeData);

    logger.info('Resume updated successfully', { resumeId });

    return {
      id: resumeId,
      url: `${this.baseUrl}/resume/${resumeId}`,
      data: response.data,
      message: 'Resume updated successfully',
    };
  }

  private async exportResume(resumeId: string, format: string): Promise<ReactiveResumeResult> {
    if (!resumeId) {
      throw new Error('Resume ID is required for export');
    }

    const response = await this.makeApiCall('GET', `/api/resumes/${resumeId}/export`, null, {
      responseType: format === 'pdf' ? 'arraybuffer' : 'json',
      params: { format },
    });

    let downloadUrl: string;
    
    if (format === 'pdf') {
      // In a real implementation, you'd save the PDF and return a download URL
      downloadUrl = `${this.baseUrl}/api/resumes/${resumeId}/download.pdf`;
    } else {
      downloadUrl = `${this.baseUrl}/api/resumes/${resumeId}/download.${format}`;
    }

    logger.info('Resume exported successfully', { resumeId, format });

    return {
      id: resumeId,
      downloadUrl,
      data: format === 'json' ? response.data : null,
      message: `Resume exported as ${format.toUpperCase()}`,
    };
  }

  private async listResumes(): Promise<ReactiveResumeResult> {
    const response = await this.makeApiCall('GET', '/api/resumes');

    return {
      data: response.data,
      message: `Found ${response.data.length} resumes`,
    };
  }

  private async makeApiCall(method: string, endpoint: string, data?: any, config?: any): Promise<any> {
    const requestConfig = {
      method,
      url: `${this.baseUrl}${endpoint}`,
      headers: {
        'Content-Type': 'application/json',
        ...(this.apiKey && { 'Authorization': `Bearer ${this.apiKey}` }),
      },
      ...config,
    };

    if (data && (method === 'POST' || method === 'PATCH' || method === 'PUT')) {
      requestConfig.data = data;
    }

    try {
      const response = await axios(requestConfig);
      return response;
    } catch (error) {
      if (axios.isAxiosError(error)) {
        const message = error.response?.data?.message || error.message;
        throw new Error(`API call failed: ${message}`);
      }
      throw error;
    }
  }

  private convertToReactiveResumeFormat(resumeData: any): any {
    // Convert our internal resume format to Reactive Resume JSON schema
    // This is a simplified conversion - real implementation would be more comprehensive
    
    return {
      basics: {
        name: resumeData.name || '',
        email: resumeData.email || '',
        phone: resumeData.phone || '',
        location: {
          address: resumeData.location || '',
        },
        summary: resumeData.summary || '',
      },
      work: (resumeData.experiences || []).map((exp: any) => ({
        name: exp.company,
        position: exp.title,
        startDate: exp.startDate,
        endDate: exp.endDate || '',
        location: exp.location || '',
        summary: exp.description,
        highlights: exp.achievements || [],
      })),
      education: (resumeData.education || []).map((edu: any) => ({
        institution: edu.institution,
        area: edu.field || '',
        studyType: edu.degree,
        startDate: edu.startDate,
        endDate: edu.endDate || '',
      })),
      skills: (resumeData.skills || []).map((skill: any) => ({
        name: skill.name,
        level: skill.proficiency || '',
        keywords: skill.category ? [skill.category] : [],
      })),
      languages: [],
      interests: [],
      references: [],
      projects: [],
      awards: [],
      certificates: [],
      publications: [],
      volunteer: [],
    };
  }

  async healthCheck(): Promise<MCPResponse> {
    try {
      // Test API connectivity
      await this.makeApiCall('GET', '/api/health');
      
      return this.createSuccessResponse({ 
        status: 'healthy', 
        message: 'Reactive Resume API is accessible',
        baseUrl: this.baseUrl 
      });
    } catch (error) {
      return this.createErrorResponse(`Health check failed: ${error instanceof Error ? error.message : String(error)}`);
    }
  }
}