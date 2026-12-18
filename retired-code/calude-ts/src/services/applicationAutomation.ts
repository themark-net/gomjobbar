import { db } from '@/db/client';
import { logger } from '@/utils/logger';
// import { ApplicationAnswer } from '@/types';
import { DSPyModuleFactory } from '@/dspy';
import { MCPToolManager } from '@/mcp';
import { config } from '@/utils/config';

export class ApplicationAutomationService {
  private dspyFactory: DSPyModuleFactory;
  private mcpManager: MCPToolManager;

  constructor() {
    this.dspyFactory = new DSPyModuleFactory(config.dspy);
    this.mcpManager = new MCPToolManager(config.mcpTools);
  }

  async submitApplication(
    userId: string,
    jobId: string,
    resumeId: string,
    customQuestions?: Array<{ question: string; required: boolean; characterLimit?: number }>
  ): Promise<string> {
    try {
      // Get all required data
      const [job, user, resume] = await Promise.all([
        db.jobPosting.findUnique({ where: { id: jobId } }),
        db.user.findUnique({
          where: { id: userId },
          include: {
            experiences: true,
            skills: true,
            educations: true,
          },
        }),
        db.resume.findUnique({ where: { id: resumeId } }),
      ]);

      if (!job || !user || !resume) {
        throw new Error('Job, user, or resume not found');
      }

      // Create application record
      const application = await db.jobApplication.create({
        data: {
          userId,
          jobId,
          resumeId,
          status: 'pending',
        },
      });

      // Generate custom answers if questions provided
      let customAnswers: Record<string, any> = {};
      if (customQuestions && customQuestions.length > 0) {
        customAnswers = await this.generateCustomAnswers(
          customQuestions,
          job,
          user,
          application.id
        );
      }

      // Generate cover letter
      const coverLetter = await this.generateCoverLetter(job, user);

      // Submit application using AIHawk
      const submissionResult = await this.submitApplicationViaAIHawk({
        job,
        resume,
        coverLetter,
        customAnswers,
      });

      // Update application with results
      await db.jobApplication.update({
        where: { id: application.id },
        data: {
          status: submissionResult.success ? 'applied' : 'failed',
          appliedAt: submissionResult.success ? new Date() : undefined,
          customAnswers,
          coverLetter,
        },
      });

      logger.info('Application submitted', {
        applicationId: application.id,
        userId,
        jobId,
        jobTitle: job.title,
        success: submissionResult.success,
      });

      return application.id;
    } catch (error) {
      logger.error('Failed to submit application', { error, userId, jobId });
      throw new Error('Failed to submit application');
    }
  }

  private async generateCustomAnswers(
    questions: Array<{ question: string; required: boolean; characterLimit?: number }>,
    job: any,
    user: any,
    applicationId: string
  ): Promise<Record<string, any>> {
    const answers: Record<string, any> = {};
    const answerGenerator = this.dspyFactory.createApplicationQuestionAnswerer();

    for (const q of questions) {
      try {
        const questionType = this.detectQuestionType(q.question);
        
        const answer = await (answerGenerator as any).executeWithCache({
          question: q.question,
          jobDescription: job.description,
          jobTitle: job.title,
          companyName: job.company,
          questionType,
          characterLimit: q.characterLimit,
          userProfile: {
            name: user.name,
            experiences: user.experiences.map((exp: any) => ({
              title: exp.title,
              company: exp.company,
              description: exp.description,
              achievements: exp.achievements,
              skills: exp.skills,
            })),
            skills: user.skills.map((skill: any) => ({
              name: skill.name,
              category: skill.category,
              proficiency: skill.proficiency,
            })),
            education: user.educations.map((edu: any) => ({
              degree: edu.degree,
              field: edu.field,
              institution: edu.institution,
            })),
          },
        });

        answers[q.question] = {
          answer: answer.answer,
          reasoning: answer.reasoning,
          confidence: answer.confidence,
          characterCount: answer.answer.length,
          withinLimit: !q.characterLimit || answer.answer.length <= q.characterLimit,
        };

        logger.debug('Generated answer for custom question', {
          applicationId,
          question: q.question.substring(0, 50),
          answerLength: answer.answer.length,
          confidence: answer.confidence,
        });
      } catch (error) {
        logger.error('Failed to generate answer for question', {
          error,
          applicationId,
          question: q.question.substring(0, 50),
        });
        
        // Provide fallback answer
        answers[q.question] = {
          answer: 'I am interested in this opportunity and believe my background aligns well with the requirements.',
          reasoning: 'Fallback answer due to processing error',
          confidence: 0.3,
          characterCount: 90,
          withinLimit: !q.characterLimit || 90 <= q.characterLimit,
        };
      }
    }

    return answers;
  }

  private detectQuestionType(question: string): 'cover_letter' | 'motivation' | 'behavioral' | 'technical' | 'experience' | 'other' {
    const lowerQuestion = question.toLowerCase();
    
    if (lowerQuestion.includes('cover letter') || lowerQuestion.includes('why are you interested')) {
      return 'cover_letter';
    }
    if (lowerQuestion.includes('motivation') || lowerQuestion.includes('why do you want')) {
      return 'motivation';
    }
    if (lowerQuestion.includes('experience') || lowerQuestion.includes('describe a time')) {
      return 'behavioral';
    }
    if (lowerQuestion.includes('technical') || lowerQuestion.includes('how would you')) {
      return 'technical';
    }
    
    return 'other';
  }

  private async generateCoverLetter(job: any, user: any): Promise<string> {
    try {
      const answerGenerator = this.dspyFactory.createApplicationQuestionAnswerer();
      
      const coverLetterQuestion = `Write a compelling cover letter for this position that highlights my relevant experience and demonstrates my enthusiasm for the role.`;
      
      const result = await (answerGenerator as any).executeWithCache({
        question: coverLetterQuestion,
        jobDescription: job.description,
        jobTitle: job.title,
        companyName: job.company,
        questionType: 'cover_letter',
        userProfile: {
          name: user.name,
          experiences: user.experiences.map((exp: any) => ({
            title: exp.title,
            company: exp.company,
            description: exp.description,
            achievements: exp.achievements,
            skills: exp.skills,
          })),
          skills: user.skills.map((skill: any) => ({
            name: skill.name,
            category: skill.category,
            proficiency: skill.proficiency,
          })),
          education: user.educations.map((edu: any) => ({
            degree: edu.degree,
            field: edu.field,
            institution: edu.institution,
          })),
        },
      });

      return result.answer;
    } catch (error) {
      logger.error('Failed to generate cover letter', { error, jobId: job.id });
      return `Dear Hiring Manager,

I am writing to express my strong interest in the ${job.title} position at ${job.company}. My background and experience align well with the requirements for this role.

I am excited about the opportunity to contribute to your team and would welcome the chance to discuss my qualifications further.

Thank you for your consideration.

Best regards,
${user.name}`;
    }
  }

  private async submitApplicationViaAIHawk(params: {
    job: any;
    resume: any;
    coverLetter: string;
    customAnswers: Record<string, any>;
  }): Promise<{ success: boolean; error?: string }> {
    try {
      const { job, resume, coverLetter, customAnswers } = params;

      // Convert custom answers to AIHawk format
      const aihawkAnswers: Record<string, string> = {};
      for (const [question, answerData] of Object.entries(customAnswers)) {
        aihawkAnswers[question] = (answerData as any).answer;
      }

      const result = await this.mcpManager.applyToJob(
        {
          url: job.url || '',
          title: job.title,
          company: job.company,
          description: job.description,
        },
        resume.pdfUrl || '',
        coverLetter
      );

      return {
        success: result.success,
        error: result.error,
      };
    } catch (error) {
      logger.error('AIHawk submission failed', { error });
      return {
        success: false,
        error: error instanceof Error ? error.message : String(error),
      };
    }
  }

  async getApplicationStatus(applicationId: string): Promise<any> {
    try {
      const application = await db.jobApplication.findUnique({
        where: { id: applicationId },
        include: {
          job: {
            select: {
              title: true,
              company: true,
              url: true,
            },
          },
          resume: {
            select: {
              name: true,
              pdfUrl: true,
            },
          },
        },
      });

      if (!application) {
        throw new Error('Application not found');
      }

      return {
        id: application.id,
        status: application.status,
        appliedAt: application.appliedAt,
        job: application.job,
        resume: application.resume,
        customAnswers: application.customAnswers,
        coverLetter: application.coverLetter,
      };
    } catch (error) {
      logger.error('Failed to get application status', { error, applicationId });
      throw new Error('Failed to retrieve application status');
    }
  }

  async getUserApplications(userId: string, status?: string): Promise<any[]> {
    try {
      const applications = await db.jobApplication.findMany({
        where: {
          userId,
          ...(status && { status }),
        },
        include: {
          job: {
            select: {
              title: true,
              company: true,
              url: true,
            },
          },
        },
        orderBy: { createdAt: 'desc' },
      });

      return applications.map(app => ({
        id: app.id,
        status: app.status,
        appliedAt: app.appliedAt,
        createdAt: app.createdAt,
        job: app.job,
        hasCustomAnswers: !!app.customAnswers,
        hasCoverLetter: !!app.coverLetter,
      }));
    } catch (error) {
      logger.error('Failed to get user applications', { error, userId });
      throw new Error('Failed to retrieve user applications');
    }
  }

  async updateApplicationStatus(applicationId: string, status: string): Promise<void> {
    try {
      await db.jobApplication.update({
        where: { id: applicationId },
        data: { status },
      });

      logger.info('Application status updated', { applicationId, status });
    } catch (error) {
      logger.error('Failed to update application status', { error, applicationId });
      throw new Error('Failed to update application status');
    }
  }

  async getApplicationAnalytics(userId: string): Promise<any> {
    try {
      const [total, pending, applied, interviewing, rejected, accepted] = await Promise.all([
        db.jobApplication.count({ where: { userId } }),
        db.jobApplication.count({ where: { userId, status: 'pending' } }),
        db.jobApplication.count({ where: { userId, status: 'applied' } }),
        db.jobApplication.count({ where: { userId, status: 'interviewing' } }),
        db.jobApplication.count({ where: { userId, status: 'rejected' } }),
        db.jobApplication.count({ where: { userId, status: 'accepted' } }),
      ]);

      const recentActivity = await db.jobApplication.findMany({
        where: { userId },
        orderBy: { createdAt: 'desc' },
        take: 10,
        include: {
          job: {
            select: { title: true, company: true },
          },
        },
      });

      return {
        summary: {
          total,
          pending,
          applied,
          interviewing,
          rejected,
          accepted,
        },
        rates: {
          responseRate: applied > 0 ? ((interviewing + accepted) / applied) * 100 : 0,
          successRate: applied > 0 ? (accepted / applied) * 100 : 0,
        },
        recentActivity: recentActivity.map(app => ({
          id: app.id,
          status: app.status,
          appliedAt: app.appliedAt,
          jobTitle: app.job.title,
          company: app.job.company,
        })),
      };
    } catch (error) {
      logger.error('Failed to get application analytics', { error, userId });
      throw new Error('Failed to retrieve application analytics');
    }
  }
}