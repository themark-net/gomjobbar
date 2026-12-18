import { Router } from 'express';
import { ServiceManager } from '@/services';
import { logger } from '@/utils/logger';
import { APIResponse } from '@/types';

const router = Router();
const services = new ServiceManager();

// Get user dashboard
router.get('/:userId', async (req, res) => {
  try {
    const { userId } = req.params;
    
    const dashboard = await services.getUserDashboard(userId);
    
    const response: APIResponse = {
      success: true,
      data: dashboard,
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to get user dashboard', { error, userId: req.params.userId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to retrieve dashboard',
    };
    
    res.status(400).json(response);
  }
});

// Get profile optimization suggestions
router.get('/:userId/optimize', async (req, res) => {
  try {
    const { userId } = req.params;
    
    const optimization = await services.optimizeUserProfile(userId);
    
    const response: APIResponse = {
      success: true,
      data: optimization,
    };
    
    res.json(response);
  } catch (error) {
    logger.error('Failed to optimize profile', { error, userId: req.params.userId });
    
    const response: APIResponse = {
      success: false,
      error: error instanceof Error ? error.message : 'Failed to optimize profile',
    };
    
    res.status(400).json(response);
  }
});

export { router as dashboardRouter };