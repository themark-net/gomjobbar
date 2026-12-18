import express from 'express';
import cors from 'cors';
import helmet from 'helmet';
import path from 'path';
import { fileURLToPath } from 'url';
import { config, validateConfig } from '@/utils/config';
import { logger } from '@/utils/logger';
import { errorHandler, notFoundHandler } from '@/middleware/errorHandler';
import { authRouter } from '@/routes/auth';
import { jobsRouter } from '@/routes/jobs';
import { resumesRouter } from '@/routes/resumes';
import { applicationsRouter } from '@/routes/applications';
import { dashboardRouter } from '@/routes/dashboard';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

async function startServer(): Promise<void> {
  try {
    // Validate configuration
    validateConfig();

    // Create Express app
    const app = express();

    // Security middleware
    app.use(helmet());
    app.use(cors({
      origin: process.env.CORS_ORIGIN || '*',
      methods: ['GET', 'POST', 'PUT', 'PATCH', 'DELETE'],
      allowedHeaders: ['Content-Type', 'Authorization'],
    }));

    // Body parsing middleware
    app.use(express.json({ limit: '10mb' }));
    app.use(express.urlencoded({ extended: true, limit: '10mb' }));

    // Request logging
    app.use((req, res, next) => {
      logger.info('Incoming request', {
        method: req.method,
        url: req.url,
        userAgent: req.get('User-Agent'),
        ip: req.ip,
      });
      next();
    });

    // Health check endpoint
    app.get('/health', (req, res) => {
      res.json({
        success: true,
        message: 'gom-jobbar API is healthy',
        timestamp: new Date().toISOString(),
        version: process.env.npm_package_version || '1.0.0',
      });
    });

    // API routes
    app.use('/api/auth', authRouter);
    app.use('/api/jobs', jobsRouter);
    app.use('/api/resumes', resumesRouter);
    app.use('/api/applications', applicationsRouter);
    app.use('/api/dashboard', dashboardRouter);

    // Serve static files from the frontend build
    const frontendPath = path.join(__dirname, '../frontend');
    app.use(express.static(frontendPath));

    // Serve React app for all non-API routes (catch-all)
    app.get('*', (req, res, next) => {
      // Skip API routes 
      if (req.path.startsWith('/api/')) {
        return next();
      }
      res.sendFile(path.join(frontendPath, 'index.html'));
    });

    // Error handling middleware
    app.use(errorHandler);

    // Start server
    const server = app.listen(config.port, () => {
      logger.info('Server started successfully', {
        port: config.port,
        environment: process.env.NODE_ENV || 'development',
        dspyProvider: config.dspy.modelProvider,
        dspyModel: config.dspy.model,
      });
    });

    // Graceful shutdown
    const gracefulShutdown = (signal: string): void => {
      logger.info(`Received ${signal}, shutting down gracefully`);
      
      server.close(() => {
        logger.info('Server closed');
        process.exit(0);
      });

      // Force close after 10 seconds
      setTimeout(() => {
        logger.error('Forcing server shutdown');
        process.exit(1);
      }, 10000);
    };

    process.on('SIGTERM', () => gracefulShutdown('SIGTERM'));
    process.on('SIGINT', () => gracefulShutdown('SIGINT'));

  } catch (error) {
    logger.error('Failed to start server', { error });
    process.exit(1);
  }
}

// Start the server
startServer().catch((error) => {
  logger.error('Unhandled error during server startup', { error });
  process.exit(1);
});