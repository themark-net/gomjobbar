export { ExperienceJournalService } from './experienceJournal';
export { JobAnalysisPipelineService } from './jobAnalysisPipeline';
export { ResumeGenerationPipelineService } from './resumeGenerationPipeline';
export { ApplicationAutomationService } from './applicationAutomation';

import { ExperienceJournalService } from './experienceJournal';
import { JobAnalysisPipelineService } from './jobAnalysisPipeline';
import { ResumeGenerationPipelineService } from './resumeGenerationPipeline';
import { ApplicationAutomationService } from './applicationAutomation';
import { logger } from '@/utils/logger';

export class ServiceManager {
  public experienceJournal: ExperienceJournalService;
  public jobAnalysis: JobAnalysisPipelineService;
  public resumeGeneration: ResumeGenerationPipelineService;
  public applicationAutomation: ApplicationAutomationService;

  constructor() {
    this.experienceJournal = new ExperienceJournalService();
    this.jobAnalysis = new JobAnalysisPipelineService();
    this.resumeGeneration = new ResumeGenerationPipelineService();
    this.applicationAutomation = new ApplicationAutomationService();

    logger.info('Service manager initialized with all services');
  }

  // End-to-end workflow methods
  async completeJobApplicationWorkflow(
    userId: string,
    jobData: {
      title: string;
      company: string;
      description: string;
      requirements?: string;
      url?: string;
    },
    customQuestions?: Array<{ question: string; required: boolean; characterLimit?: number }>
  ): Promise<{
    jobId: string;
    fitAssessment: any;
    resumeId: string;
    applicationId: string;
  }> {
    try {
      logger.info('Starting complete job application workflow', { userId, jobTitle: jobData.title });

      // Step 1: Analyze job posting
      const jobId = await this.jobAnalysis.analyzeJobPosting(
        jobData.title,
        jobData.company,
        jobData.description,
        jobData.requirements,
        jobData.url
      );

      // Step 2: Assess job fit
      const fitAssessment = await this.jobAnalysis.assessJobFit(jobId, userId);

      // Step 3: Generate targeted resume
      const resumeId = await this.resumeGeneration.generateTargetedResume(userId, jobId);

      // Step 4: Submit application
      const applicationId = await this.applicationAutomation.submitApplication(
        userId,
        jobId,
        resumeId,
        customQuestions
      );

      logger.info('Complete job application workflow finished', {
        userId,
        jobId,
        resumeId,
        applicationId,
        fitScore: fitAssessment.overallScore,
      });

      return {
        jobId,
        fitAssessment,
        resumeId,
        applicationId,
      };
    } catch (error) {
      logger.error('Complete job application workflow failed', { error, userId, jobTitle: jobData.title });
      throw new Error('Job application workflow failed');
    }
  }

  async batchJobAnalysis(
    userId: string,
    jobUrls: string[],
    maxConcurrent: number = 3
  ): Promise<Array<{ url: string; jobId?: string; error?: string }>> {
    const results: Array<{ url: string; jobId?: string; error?: string }> = [];
    
    // Process jobs in batches to avoid overwhelming the system
    for (let i = 0; i < jobUrls.length; i += maxConcurrent) {
      const batch = jobUrls.slice(i, i + maxConcurrent);
      
      const batchPromises = batch.map(async (url) => {
        try {
          // This would typically scrape the job details first
          // For now, we'll create a placeholder job
          const jobId = await this.jobAnalysis.analyzeJobPosting(
            'Job Title', // Would be scraped
            'Company Name', // Would be scraped
            'Job description placeholder', // Would be scraped
            undefined,
            url
          );
          
          // Assess fit for this user
          await this.jobAnalysis.assessJobFit(jobId, userId);
          
          return { url, jobId };
        } catch (error) {
          logger.error('Batch job analysis failed for URL', { error, url });
          return { url, error: error instanceof Error ? error.message : String(error) };
        }
      });

      const batchResults = await Promise.all(batchPromises);
      results.push(...batchResults);
    }

    logger.info('Batch job analysis completed', { 
      userId, 
      totalJobs: jobUrls.length, 
      successful: results.filter(r => r.jobId).length 
    });

    return results;
  }

  async getUserDashboard(userId: string): Promise<any> {
    try {
      const [
        userProfile,
        prioritizedJobs,
        recentResumes,
        applicationStats,
        jobAnalytics,
        resumeAnalytics,
        applicationAnalytics
      ] = await Promise.all([
        this.experienceJournal.getFullUserProfile(userId),
        this.jobAnalysis.getPrioritizedJobs(userId, 10),
        this.resumeGeneration.getResumeVersions(userId),
        this.applicationAutomation.getUserApplications(userId),
        this.jobAnalysis.getJobAnalytics(userId),
        this.resumeGeneration.getResumeAnalytics(userId),
        this.applicationAutomation.getApplicationAnalytics(userId),
      ]);

      return {
        user: {
          id: userProfile.id,
          name: userProfile.name,
          email: userProfile.email,
          experienceCount: userProfile.experiences.length,
          skillsCount: userProfile.skills.length,
          educationCount: userProfile.educations.length,
        },
        jobs: {
          prioritized: prioritizedJobs.slice(0, 5), // Top 5 matches
          analytics: jobAnalytics,
        },
        resumes: {
          recent: recentResumes.slice(0, 3), // Last 3 resumes
          analytics: resumeAnalytics,
        },
        applications: {
          recent: applicationStats.slice(0, 5), // Last 5 applications
          analytics: applicationAnalytics,
        },
      };
    } catch (error) {
      logger.error('Failed to get user dashboard', { error, userId });
      throw new Error('Failed to retrieve user dashboard');
    }
  }

  async optimizeUserProfile(userId: string): Promise<any> {
    try {
      const userProfile = await this.experienceJournal.getFullUserProfile(userId);
      
      // Analyze current profile and suggest improvements
      const suggestions = {
        experiences: [],
        skills: [],
        general: [],
      };

      // Check for missing achievements in experiences
      for (const exp of userProfile.experiences) {
        if (exp.achievements.length === 0) {
          (suggestions.experiences as any[]).push({
            experienceId: exp.id,
            suggestion: `Add quantified achievements for your ${exp.title} role at ${exp.company}`,
            priority: 'high',
          });
        }
      }

      // Check for skills without proficiency levels
      const unratedSkills = userProfile.skills.filter((skill: any) => !skill.proficiency || skill.proficiency === 'unknown');
      if (unratedSkills.length > 0) {
        (suggestions.skills as any[]).push({
          suggestion: `Rate proficiency levels for ${unratedSkills.length} skills`,
          skills: unratedSkills.slice(0, 5).map((s: any) => s.name),
          priority: 'medium',
        });
      }

      // General profile completeness
      if (userProfile.experiences.length < 3) {
        (suggestions.general as any[]).push({
          suggestion: 'Add more work experiences to strengthen your profile',
          priority: 'high',
        });
      }

      logger.info('User profile optimization completed', { 
        userId, 
        suggestionCount: suggestions.experiences.length + suggestions.skills.length + suggestions.general.length 
      });

      return {
        profileCompleteness: this.calculateProfileCompleteness(userProfile),
        suggestions,
        nextSteps: this.generateNextSteps(suggestions),
      };
    } catch (error) {
      logger.error('Failed to optimize user profile', { error, userId });
      throw new Error('Failed to optimize user profile');
    }
  }

  private calculateProfileCompleteness(profile: any): number {
    let score = 0;
    // let maxScore = 100;

    // Basic info (20 points)
    if (profile.name) score += 10;
    if (profile.email) score += 10;

    // Experiences (40 points)
    if (profile.experiences.length > 0) score += 20;
    const experiencesWithAchievements = profile.experiences.filter((exp: any) => exp.achievements.length > 0);
    score += Math.min(20, (experiencesWithAchievements.length / profile.experiences.length) * 20);

    // Skills (20 points)
    if (profile.skills.length > 0) score += 10;
    const ratedSkills = profile.skills.filter((skill: any) => skill.proficiency && skill.proficiency !== 'unknown');
    score += Math.min(10, (ratedSkills.length / profile.skills.length) * 10);

    // Education (20 points)
    if (profile.educations.length > 0) score += 20;

    return Math.round(score);
  }

  private generateNextSteps(suggestions: any): string[] {
    const steps: string[] = [];
    
    const highPriorityCount = [
      ...suggestions.experiences,
      ...suggestions.skills,
      ...suggestions.general,
    ].filter(s => s.priority === 'high').length;

    if (highPriorityCount > 0) {
      steps.push(`Address ${highPriorityCount} high-priority profile improvements`);
    }

    if (suggestions.experiences.length > 0) {
      steps.push('Add quantified achievements to your work experiences');
    }

    if (suggestions.skills.length > 0) {
      steps.push('Rate your skill proficiency levels');
    }

    if (steps.length === 0) {
      steps.push('Your profile looks complete! Start applying to jobs that match your skills.');
    }

    return steps;
  }
}