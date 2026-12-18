import { DSPyModule } from './base';
import { LinkedInProfile, LinkedInProfileSchema, DSPyConfig } from '@/types';
import { logger } from '@/utils/logger';

interface ParseLinkedInProfileInput {
  rawProfileData: string;
  profileUrl?: string;
}

export class ParseLinkedInProfile extends DSPyModule<ParseLinkedInProfileInput, LinkedInProfile> {
  constructor(config: DSPyConfig) {
    super(config, 'ParseLinkedInProfile');
  }

  async execute(input: ParseLinkedInProfileInput): Promise<LinkedInProfile> {
    const systemPrompt = `You are an expert at parsing LinkedIn profile data and extracting structured information. 
Your task is to clean, structure, and normalize LinkedIn profile data into a consistent format.

Key requirements:
1. Extract all relevant professional experience with proper date formatting
2. Normalize job titles and company names
3. Clean up and enhance job descriptions
4. Extract and categorize skills
5. Parse education information accurately
6. Handle incomplete or messy data gracefully

Return the result as a valid JSON object matching the LinkedInProfile schema.`;

    const prompt = `Parse and structure the following LinkedIn profile data:

Raw Profile Data:
${input.rawProfileData}

${input.profileUrl ? `Profile URL: ${input.profileUrl}` : ''}

Please extract and structure this data into a clean, normalized format. Focus on:
- Professional experiences with clear start/end dates
- Education history
- Skills and competencies
- Summary/headline information
- Location details

Return only valid JSON that matches the expected schema.`;

    try {
      const response = await this.callLLM(prompt, systemPrompt);
      
      // Parse and validate the JSON response
      const parsedData = JSON.parse(response);
      const validatedProfile = LinkedInProfileSchema.parse(parsedData);
      
      logger.info('LinkedIn profile parsed successfully', {
        experienceCount: validatedProfile.experiences.length,
        skillsCount: validatedProfile.skills.length,
        educationCount: validatedProfile.education.length,
      });

      return validatedProfile;
    } catch (error) {
      logger.error('Failed to parse LinkedIn profile', { error, input });
      
      // Return a minimal valid profile structure if parsing fails
      return {
        name: 'Unknown',
        experiences: [],
        education: [],
        skills: [],
      };
    }
  }

  // Helper method to clean and normalize experience descriptions
  private cleanDescription(description: string): string {
    return description
      .replace(/\s+/g, ' ')
      .replace(/[^\w\s.,!?-]/g, '')
      .trim();
  }

  // Helper method to parse dates in various formats
  private parseDate(dateString: string): string {
    try {
      const date = new Date(dateString);
      return date.toISOString().split('T')[0]; // Return YYYY-MM-DD format
    } catch {
      return dateString; // Return original if parsing fails
    }
  }
}