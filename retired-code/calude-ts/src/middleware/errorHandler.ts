import { Request, Response, NextFunction } from 'express';
import { logger } from '@/utils/logger';
import { APIResponse } from '@/types';

export function errorHandler(
  error: Error,
  req: Request,
  res: Response,
  _next: NextFunction
): void {
  logger.error('Unhandled error in request', {
    error: error.message,
    stack: error.stack,
    method: req.method,
    url: req.url,
    body: req.body,
    params: req.params,
    query: req.query,
  });

  // Handle specific error types
  if (error.name === 'ValidationError') {
    const response: APIResponse = {
      success: false,
      error: 'Validation failed',
      message: error.message,
    };
    res.status(400).json(response);
    return;
  }

  if (error.name === 'PrismaClientKnownRequestError') {
    const response: APIResponse = {
      success: false,
      error: 'Database error',
      message: 'A database error occurred',
    };
    res.status(500).json(response);
    return;
  }

  // Default error response
  const response: APIResponse = {
    success: false,
    error: 'Internal server error',
    message: process.env.NODE_ENV === 'development' ? error.message : 'An unexpected error occurred',
  };

  res.status(500).json(response);
}

export function notFoundHandler(req: Request, res: Response): void {
  const response: APIResponse = {
    success: false,
    error: 'Not found',
    message: `Route ${req.method} ${req.url} not found`,
  };

  res.status(404).json(response);
}