import { DSPyModuleFactory } from '../src/dspy';
import { config } from '../src/utils/config';
import { logger } from '../src/utils/logger';
import { db } from '../src/db/client';

async function optimizeDSPyModules(): Promise<void> {
  try {
    logger.info('Starting DSPy module optimization...');

    const factory = new DSPyModuleFactory(config.dspy);

    // Get cache statistics
    const cacheStats = await db.dSPyCache.groupBy({
      by: ['module'],
      _count: {
        id: true,
      },
      _avg: {
        hitCount: true,
      },
    });

    logger.info('DSPy cache statistics', { cacheStats });

    // Analyze performance by module
    for (const stat of cacheStats) {
      const module = stat.module;
      const totalCalls = stat._count.id;
      const avgHitCount = stat._avg.hitCount || 0;

      logger.info(`Module: ${module}`, {
        totalCachedCalls: totalCalls,
        averageHitCount: avgHitCount,
        cacheEfficiency: avgHitCount > 1 ? 'Good' : 'Low',
      });

      // Provide optimization recommendations
      if (avgHitCount < 2) {
        logger.warn(`Low cache efficiency for ${module} - consider adjusting input normalization`);
      }
    }

    // Clean up expired cache entries
    const deletedEntries = await db.dSPyCache.deleteMany({
      where: {
        expiresAt: {
          lt: new Date(),
        },
      },
    });

    logger.info('Cleaned up expired cache entries', { deletedCount: deletedEntries.count });

    // Analyze cost optimization opportunities
    await analyzeCostOptimization();

    logger.info('DSPy optimization completed');

  } catch (error) {
    logger.error('DSPy optimization failed', { error });
    throw error;
  } finally {
    await db.$disconnect();
  }
}

async function analyzeCostOptimization(): Promise<void> {
  logger.info('Analyzing cost optimization opportunities...');

  // Get recent cache entries by model
  const recentCalls = await db.dSPyCache.findMany({
    where: {
      createdAt: {
        gte: new Date(Date.now() - 24 * 60 * 60 * 1000), // Last 24 hours
      },
    },
    orderBy: {
      createdAt: 'desc',
    },
    take: 100,
  });

  const moduleUsage = recentCalls.reduce((acc, call) => {
    acc[call.module] = (acc[call.module] || 0) + 1;
    return acc;
  }, {} as Record<string, number>);

  logger.info('Recent module usage (last 24h)', moduleUsage);

  // Recommendations
  const totalCalls = Object.values(moduleUsage).reduce((sum, count) => sum + count, 0);
  
  if (totalCalls > 100) {
    logger.info('High API usage detected - consider increasing cache TTL');
  }

  const mostUsedModule = Object.entries(moduleUsage).sort(([,a], [,b]) => b - a)[0];
  if (mostUsedModule && mostUsedModule[1] > totalCalls * 0.5) {
    logger.info(`Module ${mostUsedModule[0]} accounts for >50% of calls - consider optimizing its prompts`);
  }
}

// Run optimization if this script is executed directly
if (require.main === module) {
  optimizeDSPyModules()
    .then(() => {
      console.log('DSPy optimization completed');
      process.exit(0);
    })
    .catch((error) => {
      console.error('DSPy optimization failed:', error);
      process.exit(1);
    });
}

export { optimizeDSPyModules };