export { DSPyModule } from './base';
export { ParseLinkedInProfile } from './parseLinkedInProfile';
export { JobFitAssessor } from './jobFitAssessor';
export { GenerateTargetedResume } from './generateTargetedResume';
export { ApplicationQuestionAnswerer } from './applicationQuestionAnswerer';

import { DSPyConfig } from '@/types';
import { ParseLinkedInProfile } from './parseLinkedInProfile';
import { JobFitAssessor } from './jobFitAssessor';
import { GenerateTargetedResume } from './generateTargetedResume';
import { ApplicationQuestionAnswerer } from './applicationQuestionAnswerer';

// Factory for creating DSPy modules with configuration
export class DSPyModuleFactory {
  private config: DSPyConfig;

  constructor(config: DSPyConfig) {
    this.config = config;
  }

  createParseLinkedInProfile(): ParseLinkedInProfile {
    return new ParseLinkedInProfile(this.config);
  }

  createJobFitAssessor(): JobFitAssessor {
    return new JobFitAssessor(this.config);
  }

  createGenerateTargetedResume(): GenerateTargetedResume {
    return new GenerateTargetedResume(this.config);
  }

  createApplicationQuestionAnswerer(): ApplicationQuestionAnswerer {
    return new ApplicationQuestionAnswerer(this.config);
  }

  // Update configuration for all modules
  updateConfig(newConfig: Partial<DSPyConfig>): void {
    this.config = { ...this.config, ...newConfig };
  }

  // Get current configuration
  getConfig(): DSPyConfig {
    return { ...this.config };
  }
}