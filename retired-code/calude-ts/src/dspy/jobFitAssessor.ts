import { DSPyModule } from './base';
import { JobFitAssessment, JobFitAssessmentSchema, DSPyConfig } from '@/types';
import { logger } from '@/utils/logger';

interface JobFitAssessorInput {
  jobDescription: string;
  jobTitle: string;
  jobRequirements?: string;
  userExperiences: Array<{
    title: string;
    company: string;
    description: string;
    skills: string[];
    achievements: string[];
  }>;
  userSkills: Array<{
    name: string;
    category: string;
    proficiency: string;
    yearsUsed?: number;
  }>;
  userEducation: Array<{
    degree: string;
    field?: string;
    institution: string;
  }>;
}

export class JobFitAssessor extends DSPyModule<JobFitAssessorInput, JobFitAssessment> {
  constructor(config: DSPyConfig) {
    super(config, 'JobFitAssessor');
  }

  async execute(input: JobFitAssessorInput): Promise<JobFitAssessment> {
    const systemPrompt = `You are an expert talent assessor specializing in matching candidates to job opportunities. 
Your role is to provide detailed, objective analysis of how well a candidate fits a specific job.

Assessment Criteria:
1. Skills Match (0-100): How well the candidate's technical and soft skills align with job requirements
2. Experience Match (0-100): Relevance of work history, seniority level, and industry experience  
3. Qualification Match (0-100): Education, certifications, and formal qualifications
4. Overall Score (0-100): Weighted average considering all factors

Provide specific, actionable feedback including:
- Missing skills that would strengthen the application
- Areas where the candidate excels
- Concrete recommendations for improvement
- Clear reasoning for each score

Be honest but constructive in your assessment.`;

    const prompt = `Assess the fit between this candidate and job opportunity:

JOB POSTING:
Title: ${input.jobTitle}
Description: ${input.jobDescription}
${input.jobRequirements ? `Requirements: ${input.jobRequirements}` : ''}

CANDIDATE PROFILE:

Work Experience:
${input.userExperiences.map(exp => `
- ${exp.title} at ${exp.company}
  Description: ${exp.description}
  Skills: ${exp.skills.join(', ')}
  Key Achievements: ${exp.achievements.join(', ')}
`).join('\n')}

Skills:
${input.userSkills.map(skill => `
- ${skill.name} (${skill.category}, ${skill.proficiency}${skill.yearsUsed ? `, ${skill.yearsUsed} years` : ''})
`).join('')}

Education:
${input.userEducation.map(edu => `
- ${edu.degree}${edu.field ? ` in ${edu.field}` : ''} from ${edu.institution}
`).join('')}

Provide a detailed assessment with scores, reasoning, and recommendations. Return as valid JSON matching the JobFitAssessment schema.`;

    try {
      const response = await this.callLLM(prompt, systemPrompt);
      
      // Parse and validate the JSON response
      const parsedAssessment = JSON.parse(response);
      const validatedAssessment = JobFitAssessmentSchema.parse({
        ...parsedAssessment,
        jobId: '', // Will be set by caller
      });
      
      logger.info('Job fit assessment completed', {
        overallScore: validatedAssessment.overallScore,
        skillsMatch: validatedAssessment.skillsMatch,
        experienceMatch: validatedAssessment.experienceMatch,
        jobTitle: input.jobTitle,
      });

      return validatedAssessment;
    } catch (error) {
      logger.error('Failed to assess job fit', { error, jobTitle: input.jobTitle });
      
      // Return a basic assessment if parsing fails
      return {
        jobId: '',
        overallScore: 50,
        skillsMatch: 50,
        experienceMatch: 50,
        qualificationMatch: 50,
        reasoning: 'Assessment failed - manual review required',
        recommendations: ['Manual assessment needed due to processing error'],
        missingSkills: [],
        strengthAreas: [],
      };
    }
  }

  // Helper method to extract keywords from job description
  private extractJobKeywords(description: string, requirements?: string): string[] {
    const text = `${description} ${requirements || ''}`.toLowerCase();
    
    // Common technical keywords to look for
    const techKeywords = [
      'javascript', 'typescript', 'python', 'java', 'react', 'node.js', 'aws', 'docker',
      'kubernetes', 'sql', 'mongodb', 'postgresql', 'git', 'agile', 'scrum', 'ci/cd',
      'machine learning', 'ai', 'data science', 'cloud', 'microservices', 'api'
    ];

    return techKeywords.filter(keyword => text.includes(keyword));
  }

  // Helper method to calculate weighted score
  private calculateWeightedScore(skills: number, experience: number, qualifications: number): number {
    // Weights: skills 40%, experience 40%, qualifications 20%
    return Math.round(skills * 0.4 + experience * 0.4 + qualifications * 0.2);
  }
}