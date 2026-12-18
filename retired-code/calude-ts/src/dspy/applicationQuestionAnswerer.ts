import { DSPyModule } from './base';
import { ApplicationAnswer, ApplicationAnswerSchema, DSPyConfig } from '@/types';
import { logger } from '@/utils/logger';

interface ApplicationQuestionAnswererInput {
  question: string;
  jobDescription: string;
  jobTitle: string;
  companyName: string;
  questionType?: 'cover_letter' | 'motivation' | 'experience' | 'technical' | 'behavioral' | 'other';
  characterLimit?: number;
  userProfile: {
    name: string;
    experiences: Array<{
      title: string;
      company: string;
      description: string;
      achievements: string[];
      skills: string[];
    }>;
    skills: Array<{
      name: string;
      category: string;
      proficiency: string;
    }>;
    education: Array<{
      degree: string;
      field?: string;
      institution: string;
    }>;
  };
  context?: {
    previousAnswers?: Array<{
      question: string;
      answer: string;
    }>;
    applicationNotes?: string;
  };
}

export class ApplicationQuestionAnswerer extends DSPyModule<ApplicationQuestionAnswererInput, ApplicationAnswer> {
  constructor(config: DSPyConfig) {
    super(config, 'ApplicationQuestionAnswerer');
  }

  async execute(input: ApplicationQuestionAnswererInput): Promise<ApplicationAnswer> {
    const systemPrompt = `You are an expert application question answerer who helps candidates craft compelling, authentic responses to job application questions. 

Your responses should:
1. Be authentic and specific to the candidate's background
2. Directly address the question asked
3. Use the STAR method for behavioral questions (Situation, Task, Action, Result)
4. Incorporate relevant keywords naturally
5. Stay within character/word limits
6. Be professional yet personable
7. Demonstrate value proposition clearly

Question Types:
- Cover Letter: Compelling narrative about fit and motivation
- Motivation: Why interested in role/company
- Experience: Specific examples from work history
- Technical: Demonstrate technical competency
- Behavioral: STAR method examples
- Other: Adapt approach based on question content`;

    const questionTypeContext = this.getQuestionTypeContext(input.questionType);
    const characterLimitNote = input.characterLimit ? `\n\nIMPORTANT: Keep response under ${input.characterLimit} characters.` : '';

    const prompt = `Answer this job application question:

QUESTION: "${input.question}"
${input.questionType ? `Question Type: ${input.questionType}` : ''}
${characterLimitNote}

JOB CONTEXT:
Position: ${input.jobTitle}
Company: ${input.companyName}
Job Description: ${input.jobDescription}

CANDIDATE PROFILE:
Name: ${input.userProfile.name}

Work Experience:
${input.userProfile.experiences.map(exp => `
- ${exp.title} at ${exp.company}
  Description: ${exp.description}
  Key Achievements: ${exp.achievements.join(', ')}
  Skills: ${exp.skills.join(', ')}
`).join('\n')}

Skills: ${input.userProfile.skills.map(s => s.name).join(', ')}

Education: ${input.userProfile.education.map(e => `${e.degree}${e.field ? ` in ${e.field}` : ''} from ${e.institution}`).join(', ')}

${input.context?.previousAnswers ? `
Previous Answers in This Application:
${input.context.previousAnswers.map(pa => `Q: ${pa.question}\nA: ${pa.answer}`).join('\n\n')}
` : ''}

${input.context?.applicationNotes ? `Additional Context: ${input.context.applicationNotes}` : ''}

${questionTypeContext}

Provide a response that:
1. Directly answers the question
2. Uses specific examples from the candidate's background
3. Demonstrates fit for the role
4. Includes relevant keywords naturally
5. Shows personality and authenticity
${input.characterLimit ? '6. Stays within the character limit' : ''}

Return as JSON with the answer, reasoning, keywords used, and confidence score.`;

    try {
      const response = await this.callLLM(prompt, systemPrompt);
      
      // Parse and validate the JSON response
      const parsedAnswer = JSON.parse(response);
      const validatedAnswer = ApplicationAnswerSchema.parse({
        question: input.question,
        ...parsedAnswer,
      });
      
      // Validate character limit if specified
      if (input.characterLimit && validatedAnswer.answer.length > input.characterLimit) {
        logger.warn('Generated answer exceeds character limit', {
          limit: input.characterLimit,
          actual: validatedAnswer.answer.length,
          question: input.question.substring(0, 50),
        });
      }

      logger.info('Application question answered successfully', {
        questionType: input.questionType,
        answerLength: validatedAnswer.answer.length,
        confidence: validatedAnswer.confidence,
        keywordCount: validatedAnswer.keywords.length,
      });

      return validatedAnswer;
    } catch (error) {
      logger.error('Failed to answer application question', { 
        error, 
        question: input.question.substring(0, 100),
        jobTitle: input.jobTitle 
      });
      
      // Return a basic response if generation fails
      return {
        question: input.question,
        answer: 'I am interested in this position and believe my background aligns well with the requirements. I would welcome the opportunity to discuss my qualifications further.',
        reasoning: 'Generic response due to processing error - manual review required',
        keywords: [],
        confidence: 0.3,
      };
    }
  }

  private getQuestionTypeContext(questionType?: string): string {
    switch (questionType) {
      case 'cover_letter':
        return `
This is a cover letter question. Structure your response with:
1. Strong opening that shows enthusiasm and fit
2. 2-3 specific examples of relevant experience/achievements
3. Closing that reiterates interest and requests next steps
Keep it concise but compelling.`;

      case 'motivation':
        return `
This is asking about your motivation. Focus on:
1. Specific aspects of the role/company that excite you
2. How this aligns with your career goals
3. What unique value you bring
Be genuine and specific.`;

      case 'experience':
        return `
This is asking about your experience. Use specific examples:
1. Choose most relevant experience
2. Quantify results where possible
3. Connect directly to job requirements
4. Show progression and growth`;

      case 'behavioral':
        return `
This is a behavioral question. Use the STAR method:
- Situation: Set the context
- Task: Explain your responsibility
- Action: Describe what you did
- Result: Share the outcome with metrics if possible`;

      case 'technical':
        return `
This is a technical question. Structure your response:
1. Demonstrate understanding of the technical concept
2. Provide specific examples from your experience
3. Mention relevant tools/technologies
4. Show problem-solving approach`;

      default:
        return 'Tailor your response to directly address what the question is asking while showcasing relevant experience and skills.';
    }
  }

  // Helper method to extract keywords from the generated answer
  private extractAnswerKeywords(answer: string, jobDescription: string): string[] {
    const answerWords = answer.toLowerCase().match(/\b[a-zA-Z]{3,}\b/g) || [];
    const jobWords = jobDescription.toLowerCase().match(/\b[a-zA-Z]{3,}\b/g) || [];
    
    // Find overlap between answer and job description
    const jobWordSet = new Set(jobWords);
    return answerWords.filter(word => jobWordSet.has(word));
  }
}