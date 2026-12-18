import { db } from '@/db/client';
import { logger } from '@/utils/logger';
import { JobFitAssessment } from '@/types';
// import { JobProcessingResult } from '@/types';
import { DSPyModuleFactory } from '@/dspy';
import { MCPToolManager } from '@/mcp';
import { config } from '@/utils/config';
import { serializeArray, formatJobPostingForClient } from '@/utils/db-helpers';

export class JobAnalysisPipelineService {
  private dspyFactory: DSPyModuleFactory;
  private mcpManager: MCPToolManager;

  constructor() {
    this.dspyFactory = new DSPyModuleFactory(config.dspy);
    this.mcpManager = new MCPToolManager(config.mcpTools);
  }

  async analyzeJobPosting(
    jobTitle: string,
    company: string,
    jobDescription: string,
    requirements?: string,
    url?: string
  ): Promise<string> {
    try {
      // Store job posting
      const jobPosting = await db.jobPosting.create({
        data: {
          title: jobTitle,
          company,
          description: jobDescription,
          requirements,
          url,
          source: url?.includes('linkedin') ? 'linkedin' : 'manual',
          keywords: serializeArray([]), // Will be populated during analysis
        },
      });

      // Start analysis pipeline
      await this.runAnalysisPipeline(jobPosting.id);

      logger.info('Job posting analyzed and stored', { 
        jobId: jobPosting.id, 
        title: jobTitle, 
        company 
      });

      return jobPosting.id;
    } catch (error) {
      logger.error('Failed to analyze job posting', { error, jobTitle, company });
      throw new Error('Failed to analyze job posting');
    }
  }

  private async runAnalysisPipeline(jobId: string, userId?: string): Promise<void> {
    try {
      const job = await db.jobPosting.findUnique({
        where: { id: jobId },
      });

      if (!job) {
        throw new Error('Job not found');
      }

      // Step 1: ATS Keyword Analysis using Resume-Matcher
      const atsScore = await this.performATSAnalysis(job, userId);
      
      // Step 2: Extract keywords for later use
      const keywords = this.extractJobKeywords(job.description, job.requirements || undefined);

      // Update job with analysis results
      await db.jobPosting.update({
        where: { id: jobId },
        data: {
          atsScore,
          keywords: serializeArray(keywords),
        },
      });

      logger.info('Job analysis pipeline completed', { 
        jobId, 
        atsScore,
        keywordCount: keywords.length 
      });
    } catch (error) {
      logger.error('Job analysis pipeline failed', { error, jobId });
      throw error;
    }
  }

  private async performATSAnalysis(job: any, userId?: string): Promise<number> {
    try {
      // Get user's latest resume if userId provided, otherwise use sample
      let resumeContent = 'Professional with relevant experience';
      
      if (userId) {
        try {
          const latestResume = await db.resume.findFirst({
            where: { userId },
            orderBy: { updatedAt: 'desc' },
          });
          
          if (latestResume && latestResume.content) {
            // Extract text content from resume JSON for ATS analysis
            const resumeData = latestResume.content as any;
            resumeContent = [
              resumeData.basics?.summary || '',
              (resumeData.work || []).map((w: any) => `${w.position} at ${w.name}: ${w.summary || ''}`).join(' '),
              (resumeData.skills || []).map((s: any) => s.name).join(' '),
              (resumeData.education || []).map((e: any) => `${e.studyType} in ${e.area} from ${e.institution}`).join(' ')
            ].join(' ').trim();
          }
        } catch (error) {
          logger.warn('Failed to get user resume for ATS analysis, using sample', { error, userId });
        }
      }
      
      const atsResult = await this.mcpManager.analyzeResume(resumeContent, job.description);
      
      if (atsResult.success && atsResult.data?.overallScore) {
        return atsResult.data.overallScore;
      }
      
      // Fallback scoring based on keyword density
      return this.calculateBasicATSScore(job.description, job.requirements);
    } catch (error) {
      logger.warn('ATS analysis failed, using fallback scoring', { error, jobId: job.id });
      return this.calculateBasicATSScore(job.description, job.requirements);
    }
  }

  private calculateBasicATSScore(description: string, requirements?: string): number {
    const text = `${description} ${requirements || ''}`.toLowerCase();
    const words = text.split(/\s+/);
    
    // Simple heuristic: more words = higher complexity = lower ATS score
    const wordCount = words.length;
    
    if (wordCount < 100) return 85;
    if (wordCount < 200) return 75;
    if (wordCount < 300) return 65;
    return 55;
  }

  private extractJobKeywords(description: string, requirements?: string): string[] {
    const text = `${description} ${requirements || ''}`.toLowerCase();
    
    // Extract technical and business keywords
    const techKeywords = [
      'javascript', 'typescript', 'python', 'java', 'react', 'node.js', 'aws',
      'docker', 'kubernetes', 'sql', 'mongodb', 'postgresql', 'git', 'agile',
      'scrum', 'ci/cd', 'machine learning', 'ai', 'data science', 'api'
    ];

    const businessKeywords = [
      'leadership', 'management', 'strategy', 'analysis', 'communication',
      'collaboration', 'problem solving', 'innovation', 'growth', 'optimization'
    ];

    const allKeywords = [...techKeywords, ...businessKeywords];
    return allKeywords.filter(keyword => text.includes(keyword));
  }

  async assessJobFit(jobId: string, userId: string): Promise<JobFitAssessment> {
    try {
      const job = await db.jobPosting.findUnique({
        where: { id: jobId },
      });

      if (!job) {
        throw new Error('Job not found');
      }

      // Get user profile data
      const user = await db.user.findUnique({
        where: { id: userId },
        include: {
          experiences: true,
          skills: true,
          educations: true,
        },
      });

      if (!user) {
        throw new Error('User not found');
      }

      // Get user-specific ATS score for more accurate assessment
      const userSpecificAtsScore = await this.performATSAnalysis(job, userId);

      // Use DSPy JobFitAssessor
      const fitAssessor = this.dspyFactory.createJobFitAssessor();
      
      const assessment = await (fitAssessor as any).executeWithCache({
        jobDescription: job.description,
        jobTitle: job.title,
        jobRequirements: job.requirements || '',
        userExperiences: user.experiences.map(exp => ({
          title: exp.title,
          company: exp.company,
          description: exp.description,
          skills: exp.skills,
          achievements: exp.achievements,
        })),
        userSkills: user.skills.map(skill => ({
          name: skill.name,
          category: skill.category,
          proficiency: skill.proficiency,
          yearsUsed: skill.yearsUsed || undefined,
        })),
        userEducation: user.educations.map(edu => ({
          degree: edu.degree,
          field: edu.field || undefined,
          institution: edu.institution,
        })),
      });

      // Update job with fit score and user-specific ATS score
      await db.jobPosting.update({
        where: { id: jobId },
        data: {
          fitScore: assessment.overallScore,
          atsScore: userSpecificAtsScore,
        },
      });

      logger.info('Job fit assessment completed', {
        jobId,
        userId,
        overallScore: assessment.overallScore,
        skillsMatch: assessment.skillsMatch,
        userSpecificAtsScore,
      });

      return { ...assessment, jobId };
    } catch (error) {
      logger.error('Job fit assessment failed', { error, jobId, userId });
      throw new Error('Failed to assess job fit');
    }
  }

  async getPrioritizedJobs(userId: string, limit: number = 20): Promise<any[]> {
    try {
      const jobs = await db.jobPosting.findMany({
        where: {
          fitScore: { not: null },
        },
        orderBy: [
          { fitScore: 'desc' },
          { atsScore: 'desc' },
          { createdAt: 'desc' },
        ],
        take: limit,
        include: {
          applications: {
            where: { userId },
            select: { status: true, appliedAt: true },
          },
        },
      });

      // Filter out already applied jobs and add priority scoring
      return jobs
        .filter(job => job.applications.length === 0)
        .map(job => ({
          ...job,
          priorityScore: this.calculatePriorityScore(job.fitScore || undefined, job.atsScore || undefined),
          applications: undefined, // Remove applications from response
        }));
    } catch (error) {
      logger.error('Failed to get prioritized jobs', { error, userId });
      throw new Error('Failed to retrieve prioritized jobs');
    }
  }

  private calculatePriorityScore(fitScore?: number, atsScore?: number): number {
    const fit = fitScore || 50;
    const ats = atsScore || 50;
    
    // Weighted priority: 70% fit score, 30% ATS score
    return Math.round(fit * 0.7 + ats * 0.3);
  }

  async searchJobs(query: string, location?: string, maxResults: number = 20): Promise<any[]> {
    try {
      // Search LinkedIn for jobs
      const searchResult = await this.mcpManager.searchLinkedInJobs(query, maxResults);
      
      if (!searchResult.success || !searchResult.data) {
        logger.warn('LinkedIn job search failed', { query, error: searchResult.error });
        return [];
      }

      const jobs = searchResult.data;
      
      // Store discovered jobs in database
      const storedJobs = [];
      for (const job of jobs) {
        try {
          const storedJob = await db.jobPosting.create({
            data: {
              title: job.title,
              company: job.company,
              location: job.location,
              description: job.description || '',
              url: job.url,
              source: 'linkedin',
              keywords: serializeArray([]), // Will be populated during analysis
            },
          });
          
          // Start analysis pipeline for each job
          this.runAnalysisPipeline(storedJob.id).catch(error => {
            logger.error('Background job analysis failed', { error, jobId: storedJob.id });
          });
          
          storedJobs.push(storedJob);
        } catch (error) {
          logger.warn('Failed to store job from search', { error, job: job.title });
        }
      }

      logger.info('Job search completed', { 
        query, 
        found: jobs.length, 
        stored: storedJobs.length 
      });

      return storedJobs;
    } catch (error) {
      logger.error('Job search failed', { error, query });
      throw new Error('Failed to search jobs');
    }
  }

  async getJobDetails(jobId: string): Promise<any | null> {
    try {
      const job = await db.jobPosting.findUnique({
        where: { id: jobId },
      });

      if (!job) {
        logger.info('Job not found', { jobId });
        return null;
      }

      logger.info('Job details retrieved', { jobId, title: job.title, company: job.company });
      return job;
    } catch (error) {
      logger.error('Failed to get job details', { error, jobId });
      throw new Error('Failed to retrieve job details');
    }
  }

  async getJobAnalytics(userId: string): Promise<any> {
    try {
      const [totalJobs, appliedJobs, highFitJobs, avgFitScore] = await Promise.all([
        db.jobPosting.count(),
        db.jobApplication.count({ where: { userId } }),
        db.jobPosting.count({ where: { fitScore: { gte: 80 } } }),
        db.jobPosting.aggregate({
          _avg: { fitScore: true },
          where: { fitScore: { not: null } },
        }),
      ]);

      return {
        totalJobs,
        appliedJobs,
        highFitJobs,
        averageFitScore: avgFitScore._avg.fitScore || 0,
        applicationRate: totalJobs > 0 ? (appliedJobs / totalJobs) * 100 : 0,
      };
    } catch (error) {
      logger.error('Failed to get job analytics', { error, userId });
      throw new Error('Failed to retrieve job analytics');
    }
  }
}