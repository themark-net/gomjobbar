import { Router } from 'express';
import { z } from 'zod';
import { ServiceManager } from '@/services';
import { logger } from '@/utils/logger';
import { APIResponse } from '@/types';

const router = Router();
const services = new ServiceManager();

// Get all jobs with optional filters
router.get('/', async (req, res) => {
  try {
    const limit = req.query.limit ? parseInt(req.query.limit as string) : 20;
    const offset = req.query.offset ? parseInt(req.query.offset as string) : 0;
    const status = req.query.status as string;
    
    // For now, return empty array since we don't have a jobs storage service
    // In a real implementation, this would fetch from database
    const response: APIResponse = {
      success: true,
      data: [],
      message: 'Jobs retrieved successfully',
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to get jobs', { error });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to retrieve jobs',
    };
    
    res.status(400).json(response);
  }
});

// Create a new job posting
router.post('/', async (req, res) => {
  try {
    const CreateJobSchema = z.object({
      title: z.string().min(1),
      company: z.string().min(1),
      location: z.string().optional(),
      description: z.string().optional(),
      url: z.string().url().optional(),
      userId: z.string().min(1),
    });

    const jobData = CreateJobSchema.parse(req.body);
    
    // For now, simulate job creation since we don't have persistent storage
    // In a real implementation, this would save to database
    const mockJobId = `job_${Date.now()}`;
    
    logger.info('Job created successfully', { 
      jobId: mockJobId,
      title: jobData.title,
      company: jobData.company,
      userId: jobData.userId
    });
    
    const response: APIResponse = {
      success: true,
      data: { jobId: mockJobId, ...jobData },
      message: 'Job created successfully',
    };
    
    res.status(201).json(response);
  } catch (error) {
    logger.error('Failed to create job', { error, body: req.body });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to create job',
    };
    
    res.status(400).json(response);
  }
});

const AnalyzeJobSchema = z.object({
  title: z.string().min(1),
  company: z.string().min(1),
  description: z.string().min(1),
  requirements: z.string().optional(),
  url: z.string().url().optional(),
});

const SearchJobsSchema = z.object({
  query: z.string().min(1),
  location: z.string().optional(),
  maxResults: z.number().min(1).max(50).default(20),
});

const BatchAnalyzeSchema = z.object({
  jobUrls: z.array(z.string().url()).min(1).max(10),
  maxConcurrent: z.number().min(1).max(5).default(3),
});

// Analyze individual job posting
router.post('/analyze', async (req, res) => {
  try {
    const jobData = AnalyzeJobSchema.parse(req.body);
    
    const jobId = await services.jobAnalysis.analyzeJobPosting(
      jobData.title,
      jobData.company,
      jobData.description,
      jobData.requirements,
      jobData.url
    );
    
    const response: APIResponse = {
      success: true,
      data: { jobId },
      message: 'Job analyzed successfully',
    };
    
    res.status(201).json(response);
  } catch (error) {
    logger.error('Failed to analyze job', { error, body: req.body });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to analyze job',
    };
    
    res.status(400).json(response);
  }
});

// Assess job fit for specific user
router.post('/:jobId/assess-fit/:userId', async (req, res) => {
  try {
    const { jobId, userId } = req.params;
    
    const fitAssessment = await services.jobAnalysis.assessJobFit(jobId, userId);
    
    const response: APIResponse = {
      success: true,
      data: fitAssessment,
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to assess job fit', { error, jobId: req.params.jobId, userId: req.params.userId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to assess job fit',
    };
    
    res.status(400).json(response);
  }
});

// Get prioritized jobs for user
router.get('/prioritized/:userId', async (req, res) => {
  try {
    const { userId } = req.params;
    const limit = req.query.limit ? parseInt(req.query.limit as string) : 20;
    
    const jobs = await services.jobAnalysis.getPrioritizedJobs(userId, limit);
    
    const response: APIResponse = {
      success: true,
      data: jobs,
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to get prioritized jobs', { error, userId: req.params.userId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to retrieve prioritized jobs',
    };
    
    res.status(400).json(response);
  }
});

// Search for jobs
router.post('/search', async (req, res) => {
  try {
    const { query, location, maxResults } = SearchJobsSchema.parse(req.body);
    
    const jobs = await services.jobAnalysis.searchJobs(query, location, maxResults);
    
    const response: APIResponse = {
      success: true,
      data: jobs,
      message: `Found ${jobs.length} jobs`,
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to search jobs', { error, body: req.body });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to search jobs',
    };
    
    res.status(400).json(response);
  }
});

// Batch analyze multiple jobs
router.post('/batch-analyze/:userId', async (req, res) => {
  try {
    const { userId } = req.params;
    const { jobUrls, maxConcurrent } = BatchAnalyzeSchema.parse(req.body);
    
    const results = await services.batchJobAnalysis(userId, jobUrls, maxConcurrent);
    
    const successful = results.filter(r => r.jobId).length;
    
    const response: APIResponse = {
      success: true,
      data: results,
      message: `Processed ${results.length} jobs, ${successful} successful`,
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to batch analyze jobs', { error, userId: req.params.userId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to batch analyze jobs',
    };
    
    res.status(400).json(response);
  }
});

// Get job analytics for user
router.get('/analytics/:userId', async (req, res) => {
  try {
    const { userId } = req.params;
    
    const analytics = await services.jobAnalysis.getJobAnalytics(userId);
    
    const response: APIResponse = {
      success: true,
      data: analytics,
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to get job analytics', { error, userId: req.params.userId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to retrieve job analytics',
    };
    
    res.status(400).json(response);
  }
});

// Get job details
router.get('/:jobId', async (req, res) => {
  try {
    const { jobId } = req.params;
    
    const jobDetails = await services.jobAnalysis.getJobDetails(jobId);
    
    const response: APIResponse = {
      success: true,
      data: jobDetails,
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to get job details', { error, jobId: req.params.jobId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to retrieve job details',
    };
    
    res.status(404).json(response);
  }
});

export { router as jobsRouter };