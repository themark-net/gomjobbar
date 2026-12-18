import { z } from 'zod';

// LinkedIn Profile Schema
export const LinkedInProfileSchema = z.object({
  name: z.string(),
  headline: z.string().optional(),
  location: z.string().optional(),
  summary: z.string().optional(),
  experiences: z.array(z.object({
    title: z.string(),
    company: z.string(),
    location: z.string().optional(),
    startDate: z.string(),
    endDate: z.string().optional(),
    current: z.boolean().default(false),
    description: z.string(),
  })),
  education: z.array(z.object({
    institution: z.string(),
    degree: z.string(),
    field: z.string().optional(),
    startDate: z.string(),
    endDate: z.string().optional(),
  })),
  skills: z.array(z.string()),
});

export type LinkedInProfile = z.infer<typeof LinkedInProfileSchema>;

// Job Fit Assessment Schema
export const JobFitAssessmentSchema = z.object({
  jobId: z.string(),
  overallScore: z.number().min(0).max(100),
  skillsMatch: z.number().min(0).max(100),
  experienceMatch: z.number().min(0).max(100),
  qualificationMatch: z.number().min(0).max(100),
  reasoning: z.string(),
  recommendations: z.array(z.string()),
  missingSkills: z.array(z.string()),
  strengthAreas: z.array(z.string()),
});

export type JobFitAssessment = z.infer<typeof JobFitAssessmentSchema>;

// Resume Generation Schema
export const TargetedResumeSchema = z.object({
  jobId: z.string(),
  userId: z.string(),
  targetedContent: z.object({
    summary: z.string(),
    experiences: z.array(z.object({
      id: z.string(),
      title: z.string(),
      company: z.string(),
      location: z.string().optional(),
      startDate: z.string(),
      endDate: z.string().optional(),
      current: z.boolean(),
      description: z.string(),
      achievements: z.array(z.string()),
      relevantSkills: z.array(z.string()),
    })),
    skills: z.array(z.object({
      name: z.string(),
      category: z.string(),
      highlighted: z.boolean(),
    })),
    keywords: z.array(z.string()),
  }),
  atsOptimizations: z.array(z.string()),
  formatting: z.object({
    template: z.string(),
    style: z.string(),
  }),
});

export type TargetedResume = z.infer<typeof TargetedResumeSchema>;

// Application Question Answer Schema
export const ApplicationAnswerSchema = z.object({
  question: z.string(),
  answer: z.string(),
  reasoning: z.string(),
  keywords: z.array(z.string()),
  confidence: z.number().min(0).max(1),
});

export type ApplicationAnswer = z.infer<typeof ApplicationAnswerSchema>;

// MCP Tool Response Schemas
export const MCPResponseSchema = z.object({
  success: z.boolean(),
  data: z.any().optional(),
  error: z.string().optional(),
  metadata: z.record(z.any()).optional(),
});

export type MCPResponse = z.infer<typeof MCPResponseSchema>;

// DSPy Module Configuration
export const DSPyConfigSchema = z.object({
  modelProvider: z.enum(['claude', 'gemini', 'ollama']),
  model: z.string(),
  temperature: z.number().min(0).max(2).default(0.7),
  maxTokens: z.number().optional(),
  cacheEnabled: z.boolean().default(true),
  cacheTTL: z.number().default(3600),
});

export type DSPyConfig = z.infer<typeof DSPyConfigSchema>;

// API Response Types
export interface APIResponse<T = any> {
  success: boolean;
  data?: T;
  error?: string;
  message?: string;
}

// Job Processing Pipeline Types
export interface JobProcessingResult {
  jobId: string;
  atsScore?: number;
  fitAssessment?: JobFitAssessment;
  targetedResume?: TargetedResume;
  applicationAnswers?: ApplicationAnswer[];
  status: 'pending' | 'processing' | 'completed' | 'failed';
  error?: string;
}

// MCP Tool Types
export interface MCPTool {
  name: string;
  version: string;
  description: string;
  execute(params: any): Promise<MCPResponse>;
}

// Configuration Types
export interface AppConfig {
  port: number;
  database: {
    url: string;
  };
  ai: {
    claude: {
      apiKey: string;
    };
    gemini: {
      apiKey: string;
    };
  };
  dspy: DSPyConfig;
  mcpTools: {
    [key: string]: any;
  };
  redis?: {
    url: string;
  };
  logging: {
    level: string;
    file?: string;
  };
}