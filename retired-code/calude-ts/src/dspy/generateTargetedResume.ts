import { DSPyModule } from './base';
import { TargetedResume, TargetedResumeSchema, DSPyConfig } from '@/types';
import { logger } from '@/utils/logger';

interface GenerateTargetedResumeInput {
  jobDescription: string;
  jobTitle: string;
  jobRequirements?: string;
  companyName: string;
  userId: string;
  userProfile: {
    name: string;
    summary?: string;
    experiences: Array<{
      id: string;
      title: string;
      company: string;
      location?: string;
      startDate: string;
      endDate?: string;
      current: boolean;
      description: string;
      achievements: string[];
      skills: string[];
    }>;
    skills: Array<{
      name: string;
      category: string;
      proficiency: string;
      yearsUsed?: number;
    }>;
    education: Array<{
      degree: string;
      field?: string;
      institution: string;
    }>;
  };
  fitAssessment?: {
    missingSkills: string[];
    strengthAreas: string[];
    keywords: string[];
  };
}

export class GenerateTargetedResume extends DSPyModule<GenerateTargetedResumeInput, TargetedResume> {
  constructor(config: DSPyConfig) {
    super(config, 'GenerateTargetedResume');
  }

  async execute(input: GenerateTargetedResumeInput): Promise<TargetedResume> {
    const systemPrompt = `You are an expert resume writer specializing in ATS-optimized, targeted resumes. 
Your goal is to create highly targeted resume content that maximizes both ATS scores and human appeal.

Key Principles:
1. Keyword Optimization: Strategically incorporate job-relevant keywords naturally
2. Quantified Achievements: Emphasize measurable results and impact
3. Relevance Prioritization: Highlight most relevant experiences prominently
4. ATS Compatibility: Use simple formatting and standard section headers
5. Tailored Content: Customize descriptions to match specific job requirements

Focus on:
- Rewriting experience descriptions to highlight relevant skills and achievements
- Creating compelling summary that matches job requirements
- Prioritizing and emphasizing most relevant skills
- Incorporating job-specific keywords naturally
- Quantifying achievements wherever possible`;

    const prompt = `Create targeted resume content for this job application:

TARGET JOB:
Title: ${input.jobTitle}
Company: ${input.companyName}
Description: ${input.jobDescription}
${input.jobRequirements ? `Requirements: ${input.jobRequirements}` : ''}

CANDIDATE PROFILE:
Name: ${input.userProfile.name}
${input.userProfile.summary ? `Current Summary: ${input.userProfile.summary}` : ''}

Work Experience:
${input.userProfile.experiences.map(exp => `
${exp.title} at ${exp.company} (${exp.startDate} - ${exp.endDate || 'Present'})
${exp.location ? `Location: ${exp.location}` : ''}
Description: ${exp.description}
Achievements: ${exp.achievements.join(', ')}
Skills Used: ${exp.skills.join(', ')}
`).join('\n')}

Skills:
${input.userProfile.skills.map(skill => `${skill.name} (${skill.proficiency})`).join(', ')}

Education:
${input.userProfile.education.map(edu => `${edu.degree}${edu.field ? ` in ${edu.field}` : ''} - ${edu.institution}`).join(', ')}

${input.fitAssessment ? `
FIT ANALYSIS:
Missing Skills: ${input.fitAssessment.missingSkills.join(', ')}
Strength Areas: ${input.fitAssessment.strengthAreas.join(', ')}
Key Keywords: ${input.fitAssessment.keywords.join(', ')}
` : ''}

Create targeted resume content that:
1. Crafts a compelling summary that aligns with the job requirements
2. Rewrites experience descriptions to emphasize relevant skills and achievements
3. Highlights most relevant skills and keywords
4. Provides ATS optimization recommendations
5. Suggests formatting preferences

Return as valid JSON matching the TargetedResume schema.`;

    try {
      const response = await this.callLLM(prompt, systemPrompt);
      
      // Parse and validate the JSON response
      const parsedResume = JSON.parse(response);
      const validatedResume = TargetedResumeSchema.parse({
        ...parsedResume,
        jobId: '', // Will be set by caller
        userId: input.userId,
      });
      
      logger.info('Targeted resume generated successfully', {
        jobTitle: input.jobTitle,
        companyName: input.companyName,
        experienceCount: validatedResume.targetedContent.experiences.length,
        skillsCount: validatedResume.targetedContent.skills.length,
        keywordCount: validatedResume.targetedContent.keywords.length,
      });

      return validatedResume;
    } catch (error) {
      logger.error('Failed to generate targeted resume', { error, jobTitle: input.jobTitle });
      
      // Return a basic structure if generation fails
      return {
        jobId: '',
        userId: input.userId,
        targetedContent: {
          summary: input.userProfile.summary || 'Experienced professional seeking new opportunities',
          experiences: input.userProfile.experiences.map(exp => ({
            id: exp.id,
            title: exp.title,
            company: exp.company,
            location: exp.location,
            startDate: exp.startDate,
            endDate: exp.endDate,
            current: exp.current,
            description: exp.description,
            achievements: exp.achievements,
            relevantSkills: exp.skills,
          })),
          skills: input.userProfile.skills.map(skill => ({
            name: skill.name,
            category: skill.category,
            highlighted: false,
          })),
          keywords: [],
        },
        atsOptimizations: ['Manual optimization required due to processing error'],
        formatting: {
          template: 'standard',
          style: 'professional',
        },
      };
    }
  }

  // Helper method to extract and prioritize keywords
  private extractKeywords(jobDescription: string, requirements?: string): string[] {
    const text = `${jobDescription} ${requirements || ''}`.toLowerCase();
    
    // Extract keywords using simple pattern matching
    const words = text.match(/\b[a-zA-Z]{3,}\b/g) || [];
    const wordFreq = words.reduce((acc, word) => {
      acc[word] = (acc[word] || 0) + 1;
      return acc;
    }, {} as Record<string, number>);

    // Return top keywords sorted by frequency
    return Object.entries(wordFreq)
      .sort(([,a], [,b]) => b - a)
      .slice(0, 20)
      .map(([word]) => word);
  }

  // Helper method to rewrite achievement with impact focus
  private enhanceAchievement(achievement: string, targetKeywords: string[]): string {
    // Add quantification if missing
    if (!/\d/.test(achievement)) {
      achievement = `Successfully ${achievement.toLowerCase()}`;
    }

    // Incorporate relevant keywords naturally
    let enhancedAchievement = achievement;
    const usedKeywords: string[] = [];
    
    for (const keyword of targetKeywords) {
      if (enhancedAchievement.toLowerCase().includes(keyword.toLowerCase())) {
        // Keyword already present
        continue;
      }
      
      // Try to naturally incorporate keyword if relevant to the achievement
      if (this.isKeywordRelevant(enhancedAchievement, keyword)) {
        enhancedAchievement = this.incorporateKeyword(enhancedAchievement, keyword);
        usedKeywords.push(keyword);
        
        // Limit to 2-3 keywords per achievement to avoid keyword stuffing
        if (usedKeywords.length >= 2) break;
      }
    }

    return enhancedAchievement;
  }

  private isKeywordRelevant(achievement: string, keyword: string): boolean {
    // Check if keyword is relevant to the achievement context
    const techKeywords = ['javascript', 'python', 'react', 'node', 'aws', 'docker', 'kubernetes', 'sql', 'api', 'frontend', 'backend', 'database', 'cloud', 'agile', 'microservices'];
    const processKeywords = ['optimization', 'automation', 'implementation', 'development', 'management', 'analysis', 'integration', 'testing', 'deployment', 'monitoring'];
    
    const keywordLower = keyword.toLowerCase();
    const achievementLower = achievement.toLowerCase();
    
    // If it's a technical keyword and achievement mentions tech/dev work
    if (techKeywords.includes(keywordLower) && 
        (achievementLower.includes('develop') || achievementLower.includes('build') || 
         achievementLower.includes('implement') || achievementLower.includes('system'))) {
      return true;
    }
    
    // If it's a process keyword and achievement mentions business outcomes
    if (processKeywords.includes(keywordLower) && 
        (achievementLower.includes('improved') || achievementLower.includes('reduced') || 
         achievementLower.includes('increased') || achievementLower.includes('streamlined'))) {
      return true;
    }
    
    // Check for semantic similarity (basic word overlap)
    const achievementWords = achievementLower.split(/\s+/);
    const keywordWords = keywordLower.split(/\s+/);
    
    return keywordWords.some(kw => 
      achievementWords.some(aw => aw.includes(kw) || kw.includes(aw))
    );
  }

  private incorporateKeyword(achievement: string, keyword: string): string {
    // Try to naturally incorporate keyword without disrupting flow
    // const keywordLower = keyword.toLowerCase();
    
    // If achievement mentions technology/tools, add keyword as a tech stack item
    if (achievement.includes('using') || achievement.includes('with') || achievement.includes('implementing')) {
      return achievement.replace(/(\busing\b|\bwith\b|\bimplementing\b)/i, `$1 ${keyword}`);
    }
    
    // If achievement mentions processes, add keyword as methodology
    if (achievement.includes('improved') || achievement.includes('optimized') || achievement.includes('streamlined')) {
      return achievement.replace(/(\bimproved\b|\boptimized\b|\bstreamlined\b)/i, `$1 ${keyword} processes and`);
    }
    
    // If achievement mentions development/building, add keyword as technology
    if (achievement.includes('developed') || achievement.includes('built') || achievement.includes('created')) {
      return achievement.replace(/(\bdeveloped\b|\bbuilt\b|\bcreated\b)/i, `$1 ${keyword}-based`);
    }
    
    // Default: append keyword naturally at the end
    if (achievement.endsWith('.')) {
      return achievement.slice(0, -1) + ` leveraging ${keyword}.`;
    } else {
      return achievement + ` using ${keyword}`;
    }
  }
}