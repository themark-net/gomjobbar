import { PrismaClient } from '@prisma/client';
import { logger } from '../src/utils/logger';

async function initializeDatabase(): Promise<void> {
  const prisma = new PrismaClient();

  try {
    logger.info('Initializing database...');

    // Test database connection
    await prisma.$connect();
    logger.info('Database connection established');

    // Run migrations
    logger.info('Running database migrations...');
    // Note: In production, use `npx prisma migrate deploy`
    // For development, use `npx prisma db push`

    // Seed initial data if needed
    await seedInitialData(prisma);

    logger.info('Database initialization completed successfully');

  } catch (error) {
    logger.error('Database initialization failed', { error });
    throw error;
  } finally {
    await prisma.$disconnect();
  }
}

async function seedInitialData(prisma: PrismaClient): Promise<void> {
  logger.info('Seeding initial data...');

  // Clear cache table
  await prisma.dSPyCache.deleteMany({
    where: {
      expiresAt: {
        lt: new Date(),
      },
    },
  });

  logger.info('Initial data seeding completed');
}

// Run initialization if this script is executed directly
if (require.main === module) {
  initializeDatabase()
    .then(() => {
      console.log('Database initialization completed');
      process.exit(0);
    })
    .catch((error) => {
      console.error('Database initialization failed:', error);
      process.exit(1);
    });
}

export { initializeDatabase };