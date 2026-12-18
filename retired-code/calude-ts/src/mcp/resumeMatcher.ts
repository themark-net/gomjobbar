import { BaseMCPTool } from './base';
import { MCPResponse } from '@/types';
import { logger } from '@/utils/logger';
// import axios from 'axios';

interface ResumeMatcherParams {
  resumeText: string;
  jobDescription: string;
  analysisType?: 'keyword' | 'skills' | 'comprehensive';
}

interface ResumeMatcherResult {
  overallScore: number;
  keywordMatches: {
    matched: string[];
    missing: string[];
    score: number;
  };
  skillsAnalysis: {
    matchedSkills: string[];
    missingSkills: string[];
    skillScore: number;
  };
  suggestions: string[];
  atsCompatibility: {
    score: number;
    issues: string[];
    recommendations: string[];
  };
}

export class ResumeMatcherTool extends BaseMCPTool {
  name = 'resume_matcher';
  version = '1.0.0';
  description = 'ATS resume analysis and keyword matching tool';

  private baseUrl: string;
  private apiKey?: string;

  constructor(config: Record<string, any> = {}) {
    super(config);
    this.baseUrl = config.baseUrl || 'http://localhost:8000'; // Local Resume-Matcher instance
    this.apiKey = config.apiKey;
  }

  async execute(params: ResumeMatcherParams): Promise<MCPResponse> {
    return this.executeWithRetry(async () => {
      this.validateParams(params, ['resumeText', 'jobDescription']);

      const { resumeText, jobDescription, analysisType = 'comprehensive' } = params;

      try {
        const result = await this.analyzeResume(resumeText, jobDescription, analysisType);
        return this.createSuccessResponse(result, { analysisType });
      } catch (error) {
        logger.error('Resume matcher analysis failed', { error: error instanceof Error ? error.message : String(error) });
        return this.createErrorResponse(`Analysis failed: ${error instanceof Error ? error.message : String(error)}`);
      }
    });
  }

  private async analyzeResume(
    resumeText: string, 
    jobDescription: string, 
    _analysisType: string
  ): Promise<ResumeMatcherResult> {
    // For now, implement a simplified local analysis
    // In production, this would call the actual Resume-Matcher API
    
    const keywordAnalysis = this.analyzeKeywords(resumeText, jobDescription);
    const skillsAnalysis = this.analyzeSkills(resumeText, jobDescription);
    const atsAnalysis = this.analyzeATSCompatibility(resumeText);

    const overallScore = Math.round(
      (keywordAnalysis.score * 0.4) + 
      (skillsAnalysis.skillScore * 0.4) + 
      (atsAnalysis.score * 0.2)
    );

    const result: ResumeMatcherResult = {
      overallScore,
      keywordMatches: keywordAnalysis,
      skillsAnalysis,
      suggestions: this.generateSuggestions(keywordAnalysis, skillsAnalysis, atsAnalysis),
      atsCompatibility: atsAnalysis,
    };

    logger.info('Resume analysis completed', {
      overallScore: result.overallScore,
      keywordScore: keywordAnalysis.score,
      skillScore: skillsAnalysis.skillScore,
      atsScore: atsAnalysis.score,
    });

    return result;
  }

  private analyzeKeywords(resumeText: string, jobDescription: string): {
    matched: string[];
    missing: string[];
    score: number;
  } {
    const resumeWords = this.extractKeywords(resumeText);
    const jobWords = this.extractKeywords(jobDescription);

    const resumeWordSet = new Set(resumeWords.map(w => w.toLowerCase()));
    // const jobWordSet = new Set(jobWords.map(w => w.toLowerCase()));

    const matched = jobWords.filter(word => resumeWordSet.has(word.toLowerCase()));
    const missing = jobWords.filter(word => !resumeWordSet.has(word.toLowerCase()));

    const score = jobWords.length > 0 ? Math.round((matched.length / jobWords.length) * 100) : 0;

    return { matched, missing, score };
  }

  private analyzeSkills(resumeText: string, jobDescription: string): {
    matchedSkills: string[];
    missingSkills: string[];
    skillScore: number;
  } {
    // Common technical skills to look for
    const technicalSkills = [
      'javascript', 'typescript', 'python', 'java', 'react', 'node.js', 'express',
      'sql', 'mongodb', 'postgresql', 'aws', 'docker', 'kubernetes', 'git',
      'agile', 'scrum', 'ci/cd', 'machine learning', 'data science', 'api',
      'html', 'css', 'angular', 'vue', 'spring', 'django', 'flask'
    ];

    const resumeSkills = this.findSkillsInText(resumeText, technicalSkills);
    const jobSkills = this.findSkillsInText(jobDescription, technicalSkills);

    const matchedSkills = jobSkills.filter(skill => 
      resumeSkills.some(rSkill => rSkill.toLowerCase() === skill.toLowerCase())
    );
    
    const missingSkills = jobSkills.filter(skill => 
      !resumeSkills.some(rSkill => rSkill.toLowerCase() === skill.toLowerCase())
    );

    const skillScore = jobSkills.length > 0 ? Math.round((matchedSkills.length / jobSkills.length) * 100) : 100;

    return { matchedSkills, missingSkills, skillScore };
  }

  private analyzeATSCompatibility(resumeText: string): {
    score: number;
    issues: string[];
    recommendations: string[];
  } {
    const issues: string[] = [];
    const recommendations: string[] = [];
    let score = 100;

    // Check for common ATS issues
    if (resumeText.length < 300) {
      issues.push('Resume appears too short');
      recommendations.push('Add more detailed descriptions of your experience');
      score -= 10;
    }

    if (!/contact|email|phone/.test(resumeText.toLowerCase())) {
      issues.push('Missing contact information');
      recommendations.push('Ensure contact details are clearly visible');
      score -= 15;
    }

    if (!/experience|work|employment/.test(resumeText.toLowerCase())) {
      issues.push('Work experience section not clearly identified');
      recommendations.push('Use standard section headers like "Work Experience" or "Professional Experience"');
      score -= 10;
    }

    if (!/education|degree|university|college/.test(resumeText.toLowerCase())) {
      issues.push('Education section not clearly identified');
      recommendations.push('Include an "Education" section with your degrees');
      score -= 5;
    }

    // Check for bullet points or structured formatting
    if (!/•|·|\*|-/.test(resumeText)) {
      issues.push('Lack of bullet points or structured formatting');
      recommendations.push('Use bullet points to structure your achievements and responsibilities');
      score -= 10;
    }

    return { 
      score: Math.max(0, score), 
      issues, 
      recommendations 
    };
  }

  private extractKeywords(text: string): string[] {
    // Simple keyword extraction - in production, use more sophisticated NLP
    const words = text.toLowerCase()
      .replace(/[^\w\s]/g, ' ')
      .split(/\s+/)
      .filter(word => word.length > 2)
      .filter(word => !this.isStopWord(word));

    // Return unique words sorted by frequency
    const wordFreq = words.reduce((acc, word) => {
      acc[word] = (acc[word] || 0) + 1;
      return acc;
    }, {} as Record<string, number>);

    return Object.entries(wordFreq)
      .sort(([,a], [,b]) => b - a)
      .slice(0, 50) // Top 50 keywords
      .map(([word]) => word);
  }

  private findSkillsInText(text: string, skillsList: string[]): string[] {
    const lowerText = text.toLowerCase();
    return skillsList.filter(skill => lowerText.includes(skill.toLowerCase()));
  }

  private isStopWord(word: string): boolean {
    const stopWords = new Set([
      'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
      'of', 'with', 'by', 'from', 'up', 'about', 'into', 'through', 'during',
      'before', 'after', 'above', 'below', 'between', 'among', 'under', 'over'
    ]);
    return stopWords.has(word);
  }

  private generateSuggestions(
    keywordAnalysis: any, 
    skillsAnalysis: any, 
    atsAnalysis: any
  ): string[] {
    const suggestions: string[] = [];

    if (keywordAnalysis.score < 60) {
      suggestions.push(`Increase keyword relevance by incorporating: ${keywordAnalysis.missing.slice(0, 5).join(', ')}`);
    }

    if (skillsAnalysis.skillScore < 70) {
      suggestions.push(`Highlight missing skills: ${skillsAnalysis.missingSkills.slice(0, 3).join(', ')}`);
    }

    if (atsAnalysis.score < 80) {
      suggestions.push(...atsAnalysis.recommendations.slice(0, 2));
    }

    if (suggestions.length === 0) {
      suggestions.push('Your resume shows good alignment with the job requirements');
    }

    return suggestions;
  }

  async healthCheck(): Promise<MCPResponse> {
    try {
      // Test with sample data
      const sampleResume = 'Software Engineer with experience in JavaScript and React';
      const sampleJob = 'Looking for a JavaScript developer with React experience';
      
      await this.analyzeResume(sampleResume, sampleJob, 'keyword');
      
      return this.createSuccessResponse({ status: 'healthy', message: 'Resume matcher is operational' });
    } catch (error) {
      return this.createErrorResponse(`Health check failed: ${error instanceof Error ? error.message : String(error)}`);
    }
  }
}