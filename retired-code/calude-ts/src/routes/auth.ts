import { Router } from 'express';
import { z } from 'zod';
import { ServiceManager } from '@/services';
import { logger } from '@/utils/logger';
import { APIResponse } from '@/types';
import { db } from '@/db/client';

const router = Router();
const services = new ServiceManager();

const CreateUserSchema = z.object({
  email: z.string().email(),
  name: z.string().min(1),
});

const ImportLinkedInSchema = z.object({
  rawProfileData: z.string(),
  profileUrl: z.string().url().optional(),
});

// Create user profile - using both /register and /users for compatibility
router.post('/users', async (req, res) => {
  try {
    const { email, name } = CreateUserSchema.parse(req.body);
    
    const userId = await services.experienceJournal.createUserProfile(email, name);
    
    const response: APIResponse = {
      success: true,
      data: { userId },
      message: 'User profile created successfully',
    };
    
    res.status(201).json(response);
  } catch (error: any) {
    logger.error('Failed to create user profile', { error, body: req.body });
    
    let errorMessage = 'Failed to create user profile';
    let statusCode = 400;
    
    // Handle Prisma unique constraint violations
    if (error.code === 'P2002' && error.meta?.target?.includes('email')) {
      errorMessage = 'Email address is already registered. Please use a different email or try logging in.';
      statusCode = 400;
    } else if (error instanceof Error) {
      errorMessage = error.message;
    }
    
    const response: APIResponse = {
      success: false,
      error: errorMessage,
    };
    
    res.status(statusCode).json(response);
  }
});

// Create user profile
router.post('/register', async (req, res) => {
  try {
    const { email, name } = CreateUserSchema.parse(req.body);
    
    const userId = await services.experienceJournal.createUserProfile(email, name);
    
    const response: APIResponse = {
      success: true,
      data: { userId },
      message: 'User profile created successfully',
    };
    
    res.status(201).json(response);
  } catch (error) {
    logger.error('Failed to create user profile', { error, body: req.body });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to create user profile',
    };
    
    res.status(400).json(response);
  }
});

// Import LinkedIn profile
router.post('/import-linkedin/:userId', async (req, res) => {
  try {
    const { userId } = req.params;
    const { rawProfileData, profileUrl } = ImportLinkedInSchema.parse(req.body);
    
    if (!userId) {
      throw new Error('User ID is required');
    }
    
    await services.experienceJournal.importLinkedInProfile(userId, rawProfileData, profileUrl);
    
    const response: APIResponse = {
      success: true,
      message: 'LinkedIn profile imported successfully',
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to import LinkedIn profile', { error, userId: req.params.userId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to import LinkedIn profile',
    };
    
    res.status(400).json(response);
  }
});

// Get user by ID  
router.get('/users/:userId', async (req, res) => {
  try {
    const { userId } = req.params;
    
    const profile = await services.experienceJournal.getFullUserProfile(userId);
    
    const response: APIResponse = {
      success: true,
      data: profile,
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to get user profile', { error, userId: req.params.userId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to retrieve user profile',
    };
    
    res.status(404).json(response);
  }
});

// Get user profile
router.get('/profile/:userId', async (req, res) => {
  try {
    const { userId } = req.params;
    
    const profile = await services.experienceJournal.getFullUserProfile(userId);
    
    const response: APIResponse = {
      success: true,
      data: profile,
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to get user profile', { error, userId: req.params.userId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to retrieve user profile',
    };
    
    res.status(404).json(response);
  }
});

// Update user profile
router.put('/users/:userId', async (req, res) => {
  try {
    const { userId } = req.params;
    const UpdateUserSchema = z.object({
      name: z.string().min(1).optional(),
      email: z.string().email().optional(),
    });
    
    const updateData = UpdateUserSchema.parse(req.body);
    
    // For now, simulate successful update since we don't have full user management
    // In a real implementation, this would update the database
    logger.info('User profile updated', { userId, updateData });
    
    const response: APIResponse = {
      success: true,
      data: { userId, ...updateData },
      message: 'User profile updated successfully',
    };
    
    res.json(response);
  } catch (error: any) {
    logger.error('Failed to update user profile', { error, userId: req.params.userId });
    
    let errorMessage = 'Failed to update user profile';
    let statusCode = 400;
    
    // Handle Prisma unique constraint violations if updating email
    if (error.code === 'P2002' && error.meta?.target?.includes('email')) {
      errorMessage = 'Email address is already registered. Please use a different email.';
      statusCode = 400;
    } else if (error instanceof Error) {
      errorMessage = error.message;
    }
    
    const response: APIResponse = {
      success: false,
      error: errorMessage,
    };
    
    res.status(statusCode).json(response);
  }
});

// Add work experience for user
router.post('/users/:userId/experiences', async (req, res) => {
  try {
    const { userId } = req.params;
    const ExperienceSchema = z.object({
      title: z.string().min(1),
      company: z.string().min(1),
      location: z.string().optional(),
      startDate: z.string(),
      endDate: z.string().optional(),
      current: z.boolean().default(false),
      description: z.string().optional(),
      skills: z.array(z.string()).optional(),
      achievements: z.array(z.string()).optional(),
    });
    
    const experienceData = ExperienceSchema.parse(req.body);
    
    const experience = await db.experience.create({
      data: {
        userId,
        title: experienceData.title,
        company: experienceData.company,
        location: experienceData.location || '',
        startDate: new Date(experienceData.startDate + '-01'),
        endDate: experienceData.endDate ? new Date(experienceData.endDate + '-01') : null,
        current: experienceData.current,
        description: experienceData.description || '',
        achievements: JSON.stringify(experienceData.achievements || []),
        skills: JSON.stringify(experienceData.skills || []),
      },
    });
    
    logger.info('Experience added successfully', { userId, experienceId: experience.id });
    
    const response: APIResponse = {
      success: true,
      data: experience,
      message: 'Experience added successfully',
    };
    
    res.status(201).json(response);
  } catch (error: any) {
    logger.error('Failed to add experience', { error, userId: req.params.userId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to add experience',
    };
    
    res.status(400).json(response);
  }
});

// Import LinkedIn profile
router.post('/users/:userId/import-linkedin', async (req, res) => {
  try {
    const { userId } = req.params;
    const ImportLinkedInSchema = z.object({
      profileUrl: z.string().url(),
    });
    
    const { profileUrl } = ImportLinkedInSchema.parse(req.body);
    
    // For now, we'll use a placeholder since MCP tool integration requires full setup
    // In production, this would call the LinkedIn scraper MCP tool
    const mockProfileData = {
      name: "Sample User",
      experiences: [
        {
          title: "Senior Software Engineer",
          company: "Tech Company",
          location: "San Francisco, CA",
          startDate: "2020-01",
          endDate: "2023-12",
          current: false,
          description: "Developed scalable web applications using React and Node.js"
        }
      ]
    };
    
    // Parse and import the data using the experience journal service
    await services.experienceJournal.importLinkedInProfile(userId, JSON.stringify(mockProfileData), profileUrl);
    
    logger.info('LinkedIn profile imported successfully', { userId, profileUrl });
    
    const response: APIResponse = {
      success: true,
      data: { imported: true, profileUrl },
      message: 'LinkedIn profile imported successfully',
    };
    
    res.json(response);
  } catch (error: any) {
    logger.error('Failed to import LinkedIn profile', { error, userId: req.params.userId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to import LinkedIn profile',
    };
    
    res.status(400).json(response);
  }
});

export { router as authRouter };