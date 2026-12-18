import { db } from '@/db/client';
import { logger } from '@/utils/logger';
import { TargetedResume } from '@/types';
import { DSPyModuleFactory } from '@/dspy';
import { MCPToolManager } from '@/mcp';
import { config } from '@/utils/config';

export class ResumeGenerationPipelineService {
  private dspyFactory: DSPyModuleFactory;
  private mcpManager: MCPToolManager;

  constructor() {
    this.dspyFactory = new DSPyModuleFactory(config.dspy);
    this.mcpManager = new MCPToolManager(config.mcpTools);
  }

  async generateTargetedResume(userId: string, jobId: string, template?: string): Promise<string> {
    try {
      // Get job and user data
      const [job, user] = await Promise.all([
        db.jobPosting.findUnique({ where: { id: jobId } }),
        db.user.findUnique({
          where: { id: userId },
          include: {
            experiences: { orderBy: { startDate: 'desc' } },
            skills: { orderBy: { name: 'asc' } },
            educations: { orderBy: { startDate: 'desc' } },
          },
        }),
      ]);

      if (!job || !user) {
        throw new Error('Job or user not found');
      }

      // Get job fit assessment for context
      const fitAssessment = await this.getJobFitAssessment(jobId, userId);

      // Generate targeted resume content using DSPy
      const resumeGenerator = this.dspyFactory.createGenerateTargetedResume();
      
      const targetedResume = await (resumeGenerator as any).executeWithCache({
        jobDescription: job.description,
        jobTitle: job.title,
        jobRequirements: job.requirements || '',
        companyName: job.company,
        userId,
        userProfile: {
          name: user.name || '',
          summary: '', // Could be stored in user profile
          experiences: user.experiences.map(exp => ({
            id: exp.id,
            title: exp.title,
            company: exp.company,
            location: exp.location || undefined,
            startDate: exp.startDate.toISOString().split('T')[0],
            endDate: exp.endDate?.toISOString().split('T')[0],
            current: exp.current,
            description: exp.description,
            achievements: exp.achievements,
            skills: exp.skills,
          })),
          skills: user.skills.map(skill => ({
            name: skill.name,
            category: skill.category,
            proficiency: skill.proficiency,
            yearsUsed: skill.yearsUsed || undefined,
          })),
          education: user.educations.map(edu => ({
            degree: edu.degree,
            field: edu.field || undefined,
            institution: edu.institution,
          })),
        },
        fitAssessment: fitAssessment ? {
          missingSkills: fitAssessment.missingSkills,
          strengthAreas: fitAssessment.strengthAreas,
          keywords: job.keywords || [],
        } : undefined,
      });

      // Store the generated resume
      const resume = await db.resume.create({
        data: {
          userId,
          name: `${job.title} - ${job.company}`,
          jobId,
          content: JSON.stringify({ ...targetedResume, jobId, userId }),
        },
      });

      // Generate PDF using Reactive Resume
      const pdfResult = await this.generateResumePDF(resume.id, targetedResume, template);

      // Update resume with PDF URL
      if (pdfResult.success && pdfResult.data?.downloadUrl) {
        await db.resume.update({
          where: { id: resume.id },
          data: {
            pdfUrl: pdfResult.data.downloadUrl,
          },
        });
      }

      logger.info('Targeted resume generated successfully', {
        resumeId: resume.id,
        userId,
        jobId,
        jobTitle: job.title,
        hasPdf: !!pdfResult.success,
      });

      return resume.id;
    } catch (error) {
      logger.error('Failed to generate targeted resume', { error, userId, jobId });
      throw new Error('Failed to generate targeted resume');
    }
  }

  private async getJobFitAssessment(jobId: string, userId: string): Promise<any> {
    try {
      const { JobAnalysisPipelineService } = await import('./jobAnalysisPipeline');
      const jobAnalysisService = new JobAnalysisPipelineService();
      const fitAssessment = await jobAnalysisService.assessJobFit(jobId, userId);
      
      return {
        missingSkills: fitAssessment.missingSkills || [],
        strengthAreas: fitAssessment.strengthAreas || [],
        keywords: [],
      };
    } catch (error) {
      logger.warn('Failed to get fit assessment for resume generation', { error, jobId, userId });
      return {
        missingSkills: [],
        strengthAreas: [],
        keywords: [],
      };
    }
  }

  private async generateResumePDF(resumeId: string, targetedResume: TargetedResume, template?: string): Promise<any> {
    try {
      // Convert targeted resume to Reactive Resume format
      const reactiveResumeData = await this.convertToReactiveResumeFormat(targetedResume);

      // Generate PDF using MCP tool
      const pdfResult = await this.mcpManager.generateResumePDF(reactiveResumeData, template);

      return pdfResult;
    } catch (error) {
      logger.error('Failed to generate resume PDF', { error, resumeId });
      return { success: false, error: error instanceof Error ? error.message : String(error) };
    }
  }

  private async convertToReactiveResumeFormat(targetedResume: TargetedResume): Promise<any> {
    // Get user profile to populate basic info
    const { ExperienceJournalService } = await import('./experienceJournal');
    const experienceService = new ExperienceJournalService();
    const userProfile = await experienceService.getFullUserProfile(targetedResume.userId);
    
    return {
      basics: {
        name: userProfile.name || '',
        email: userProfile.email || '',
        phone: '', // Would need to add phone field to user profile
        summary: targetedResume.targetedContent.summary,
      },
      work: targetedResume.targetedContent.experiences.map(exp => ({
        name: exp.company,
        position: exp.title,
        startDate: exp.startDate,
        endDate: exp.endDate || '',
        location: exp.location || '',
        summary: exp.description,
        highlights: exp.achievements,
      })),
      skills: targetedResume.targetedContent.skills
        .filter(skill => skill.highlighted)
        .map(skill => ({
          name: skill.name,
          level: '',
          keywords: [skill.category],
        })),
      education: userProfile.educations.map((edu: any) => ({
        institution: edu.institution,
        studyType: edu.degree,
        area: edu.field || '',
        startDate: edu.startDate,
        endDate: edu.endDate || '',
        score: edu.gpa ? edu.gpa.toString() : '',
      })),
    };
  }

  async getResumeVersions(userId: string, jobId?: string): Promise<any[]> {
    try {
      const resumes = await db.resume.findMany({
        where: {
          userId,
          ...(jobId && { jobId }),
        },
        orderBy: { createdAt: 'desc' },
        include: {
          applications: {
            select: { status: true, appliedAt: true },
          },
        },
      });

      return resumes.map(resume => ({
        id: resume.id,
        name: resume.name,
        jobId: resume.jobId,
        createdAt: resume.createdAt,
        pdfUrl: resume.pdfUrl,
        htmlUrl: resume.htmlUrl,
        applicationCount: resume.applications.length,
        lastUsed: resume.applications.length > 0 
          ? Math.max(...resume.applications.map(app => app.appliedAt?.getTime() || 0))
          : null,
      }));
    } catch (error) {
      logger.error('Failed to get resume versions', { error, userId, jobId });
      throw new Error('Failed to retrieve resume versions');
    }
  }

  async updateResumeContent(resumeId: string, updates: Partial<TargetedResume>): Promise<void> {
    try {
      const resume = await db.resume.findUnique({
        where: { id: resumeId },
      });

      if (!resume) {
        throw new Error('Resume not found');
      }

      const updatedContent = {
        ...(resume.content as any),
        ...updates,
      };

      await db.resume.update({
        where: { id: resumeId },
        data: {
          content: updatedContent,
        },
      });

      // Regenerate PDF if content changed
      if (Object.keys(updates).length > 0) {
        await this.regenerateResumePDF(resumeId);
      }

      logger.info('Resume content updated', { resumeId });
    } catch (error) {
      logger.error('Failed to update resume content', { error, resumeId });
      throw new Error('Failed to update resume content');
    }
  }

  private async regenerateResumePDF(resumeId: string): Promise<void> {
    try {
      const resume = await db.resume.findUnique({
        where: { id: resumeId },
      });

      if (!resume || !resume.content) {
        throw new Error('Resume not found or has no content');
      }

      const resumeContent = typeof resume.content === 'string' ? JSON.parse(resume.content) : resume.content;
      const pdfResult = await this.generateResumePDF(resumeId, resumeContent as TargetedResume);

      if (pdfResult.success && pdfResult.data?.downloadUrl) {
        await db.resume.update({
          where: { id: resumeId },
          data: {
            pdfUrl: pdfResult.data.downloadUrl,
          },
        });
      }

      logger.info('Resume PDF regenerated', { resumeId });
    } catch (error) {
      logger.error('Failed to regenerate resume PDF', { error, resumeId });
    }
  }

  async getResumeAnalytics(userId: string): Promise<any> {
    try {
      const [totalResumes, pdfResumes, usedResumes] = await Promise.all([
        db.resume.count({ where: { userId } }),
        db.resume.count({ where: { userId, pdfUrl: { not: null } } }),
        db.resume.count({
          where: {
            userId,
            applications: { some: {} },
          },
        }),
      ]);

      const recentResumes = await db.resume.findMany({
        where: { userId },
        orderBy: { createdAt: 'desc' },
        take: 5,
        select: {
          id: true,
          name: true,
          createdAt: true,
          applications: {
            select: { status: true },
          },
        },
      });

      return {
        totalResumes,
        pdfResumes,
        usedResumes,
        conversionRate: totalResumes > 0 ? (pdfResumes / totalResumes) * 100 : 0,
        utilizationRate: totalResumes > 0 ? (usedResumes / totalResumes) * 100 : 0,
        recentActivity: recentResumes,
      };
    } catch (error) {
      logger.error('Failed to get resume analytics', { error, userId });
      throw new Error('Failed to retrieve resume analytics');
    }
  }

  async getResumeDetails(resumeId: string): Promise<any | null> {
    try {
      const resume = await db.resume.findUnique({
        where: { id: resumeId },
        include: {
          user: {
            select: {
              id: true,
              name: true,
              email: true,
            },
          },
        },
      });

      if (!resume) {
        logger.info('Resume not found', { resumeId });
        return null;
      }

      logger.info('Resume details retrieved successfully', { resumeId });

      return {
        id: resume.id,
        name: resume.name,
        userId: resume.userId,
        jobId: resume.jobId,
        content: resume.content,
        pdfUrl: resume.pdfUrl,
        htmlUrl: resume.htmlUrl,
        createdAt: resume.createdAt,
        updatedAt: resume.updatedAt,
        user: resume.user,
      };
    } catch (error) {
      logger.error('Failed to get resume details', { error, resumeId });
      throw new Error('Failed to retrieve resume details');
    }
  }

  async cloneResume(resumeId: string, newJobId?: string, newName?: string): Promise<string> {
    try {
      const originalResume = await db.resume.findUnique({
        where: { id: resumeId },
      });

      if (!originalResume) {
        throw new Error('Original resume not found');
      }

      const clonedResume = await db.resume.create({
        data: {
          userId: originalResume.userId,
          name: newName || `${originalResume.name} (Copy)`,
          jobId: newJobId || originalResume.jobId,
          content: typeof originalResume.content === 'string' ? originalResume.content : JSON.stringify(originalResume.content),
        },
      });

      logger.info('Resume cloned successfully', {
        originalId: resumeId,
        clonedId: clonedResume.id,
        newJobId,
      });

      return clonedResume.id;
    } catch (error) {
      logger.error('Failed to clone resume', { error, resumeId });
      throw new Error('Failed to clone resume');
    }
  }
}