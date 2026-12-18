import { Router } from 'express';
import { z } from 'zod';
import { ServiceManager } from '@/services';
import { logger } from '@/utils/logger';
import { APIResponse } from '@/types';

const router = Router();
const services = new ServiceManager();

// Get applications for a user
router.get('/', async (req, res) => {
  try {
    const userId = req.query.userId as string;
    const limit = req.query.limit ? parseInt(req.query.limit as string) : 20;
    const offset = req.query.offset ? parseInt(req.query.offset as string) : 0;
    
    if (!userId) {
      return res.status(400).json({
        success: false,
        error: 'userId query parameter is required',
      });
    }
    
    // For now, return empty array since applications would be stored in the database
    // In a real implementation, this would fetch from the job_applications table
    const response: APIResponse = {
      success: true,
      data: [],
      message: 'Applications retrieved successfully',
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to get applications', { error });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to retrieve applications',
    };
    
    res.status(400).json(response);
  }
});

const SubmitApplicationSchema = z.object({
  jobId: z.string().min(1),
  resumeId: z.string().min(1),
  customQuestions: z.array(z.object({
    question: z.string().min(1),
    required: z.boolean(),
    characterLimit: z.number().optional(),
  })).optional(),
});

const UpdateApplicationStatusSchema = z.object({
  status: z.enum(['pending', 'applied', 'interviewing', 'rejected', 'accepted']),
});

const CompleteWorkflowSchema = z.object({
  jobData: z.object({
    title: z.string().min(1),
    company: z.string().min(1),
    description: z.string().min(1),
    requirements: z.string().optional(),
    url: z.string().url().optional(),
  }),
  customQuestions: z.array(z.object({
    question: z.string().min(1),
    required: z.boolean(),
    characterLimit: z.number().optional(),
  })).optional(),
});

// Submit job application
router.post('/submit/:userId', async (req, res) => {
  try {
    const { userId } = req.params;
    const { jobId, resumeId, customQuestions } = SubmitApplicationSchema.parse(req.body);
    
    const applicationId = await services.applicationAutomation.submitApplication(
      userId,
      jobId,
      resumeId,
      customQuestions
    );
    
    const response: APIResponse = {
      success: true,
      data: { applicationId },
      message: 'Application submitted successfully',
    };
    
    res.status(201).json(response);
  } catch (error) {
    logger.error('Failed to submit application', { error, userId: req.params.userId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to submit application',
    };
    
    res.status(400).json(response);
  }
});

// Complete workflow (analyze job + generate resume + submit application)
router.post('/complete-workflow/:userId', async (req, res) => {
  try {
    const { userId } = req.params;
    const { jobData, customQuestions } = CompleteWorkflowSchema.parse(req.body);
    
    const result = await services.completeJobApplicationWorkflow(userId, jobData, customQuestions);
    
    const response: APIResponse = {
      success: true,
      data: result,
      message: 'Complete application workflow finished successfully',
    };
    
    res.status(201).json(response);
  } catch (error) {
    logger.error('Failed to complete workflow', { error, userId: req.params.userId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to complete application workflow',
    };
    
    res.status(400).json(response);
  }
});

// Get user applications
router.get('/user/:userId', async (req, res) => {
  try {
    const { userId } = req.params;
    const status = req.query.status as string;
    
    const applications = await services.applicationAutomation.getUserApplications(userId, status);
    
    const response: APIResponse = {
      success: true,
      data: applications,
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to get user applications', { error, userId: req.params.userId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to retrieve applications',
    };
    
    res.status(400).json(response);
  }
});

// Get application status
router.get('/:applicationId', async (req, res) => {
  try {
    const { applicationId } = req.params;
    
    const application = await services.applicationAutomation.getApplicationStatus(applicationId);
    
    const response: APIResponse = {
      success: true,
      data: application,
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to get application status', { error, applicationId: req.params.applicationId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to retrieve application status',
    };
    
    res.status(404).json(response);
  }
});

// Update application status
router.patch('/:applicationId/status', async (req, res) => {
  try {
    const { applicationId } = req.params;
    const { status } = UpdateApplicationStatusSchema.parse(req.body);
    
    await services.applicationAutomation.updateApplicationStatus(applicationId, status);
    
    const response: APIResponse = {
      success: true,
      message: 'Application status updated successfully',
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to update application status', { error, applicationId: req.params.applicationId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to update application status',
    };
    
    res.status(400).json(response);
  }
});

// Get application analytics
router.get('/analytics/:userId', async (req, res) => {
  try {
    const { userId } = req.params;
    
    const analytics = await services.applicationAutomation.getApplicationAnalytics(userId);
    
    const response: APIResponse = {
      success: true,
      data: analytics,
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to get application analytics', { error, userId: req.params.userId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to retrieve application analytics',
    };
    
    res.status(400).json(response);
  }
});

export { router as applicationsRouter };