import { Router } from 'express';
import { z } from 'zod';
import { ServiceManager } from '@/services';
import { logger } from '@/utils/logger';
import { APIResponse } from '@/types';

const router = Router();
const services = new ServiceManager();

const GenerateResumeSchema = z.object({
  jobId: z.string().min(1),
  template: z.string().optional(),
});

const UpdateResumeSchema = z.object({
  targetedContent: z.object({
    summary: z.string().optional(),
    experiences: z.array(z.any()).optional(),
    skills: z.array(z.any()).optional(),
    keywords: z.array(z.string()).optional(),
  }).optional(),
  atsOptimizations: z.array(z.string()).optional(),
  formatting: z.object({
    template: z.string().optional(),
    style: z.string().optional(),
  }).optional(),
});

const CloneResumeSchema = z.object({
  newJobId: z.string().optional(),
  newName: z.string().optional(),
});

// Generate targeted resume
router.post('/generate/:userId', async (req, res) => {
  try {
    const { userId } = req.params;
    const { jobId, template } = GenerateResumeSchema.parse(req.body);
    
    const resumeId = await services.resumeGeneration.generateTargetedResume(userId, jobId, template);
    
    const response: APIResponse = {
      success: true,
      data: { resumeId },
      message: 'Targeted resume generated successfully',
    };
    
    res.status(201).json(response);
  } catch (error) {
    logger.error('Failed to generate resume', { error, userId: req.params.userId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to generate resume',
    };
    
    res.status(400).json(response);
  }
});

// Get resume versions for user
router.get('/versions/:userId', async (req, res) => {
  try {
    const { userId } = req.params;
    const jobId = req.query.jobId as string;
    
    const resumes = await services.resumeGeneration.getResumeVersions(userId, jobId);
    
    const response: APIResponse = {
      success: true,
      data: resumes,
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to get resume versions', { error, userId: req.params.userId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to retrieve resume versions',
    };
    
    res.status(400).json(response);
  }
});

// Get specific resume
router.get('/:resumeId', async (req, res) => {
  try {
    const { resumeId } = req.params;
    
    const resumeDetails = await services.resumeGeneration.getResumeDetails(resumeId);
    
    const response: APIResponse = {
      success: true,
      data: resumeDetails,
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to get resume', { error, resumeId: req.params.resumeId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to retrieve resume',
    };
    
    res.status(404).json(response);
  }
});

// Update resume content
router.patch('/:resumeId', async (req, res) => {
  try {
    const { resumeId } = req.params;
    const updates = UpdateResumeSchema.parse(req.body);
    
    await services.resumeGeneration.updateResumeContent(resumeId, updates as any);
    
    const response: APIResponse = {
      success: true,
      message: 'Resume updated successfully',
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to update resume', { error, resumeId: req.params.resumeId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to update resume',
    };
    
    res.status(400).json(response);
  }
});

// Clone resume
router.post('/:resumeId/clone', async (req, res) => {
  try {
    const { resumeId } = req.params;
    const { newJobId, newName } = CloneResumeSchema.parse(req.body);
    
    const clonedResumeId = await services.resumeGeneration.cloneResume(resumeId, newJobId, newName);
    
    const response: APIResponse = {
      success: true,
      data: { resumeId: clonedResumeId },
      message: 'Resume cloned successfully',
    };
    
    res.status(201).json(response);
  } catch (error) {
    logger.error('Failed to clone resume', { error, resumeId: req.params.resumeId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to clone resume',
    };
    
    res.status(400).json(response);
  }
});

// Get resume analytics
router.get('/analytics/:userId', async (req, res) => {
  try {
    const { userId } = req.params;
    
    const analytics = await services.resumeGeneration.getResumeAnalytics(userId);
    
    const response: APIResponse = {
      success: true,
      data: analytics,
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to get resume analytics', { error, userId: req.params.userId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to retrieve resume analytics',
    };
    
    res.status(400).json(response);
  }
});

export { router as resumesRouter };