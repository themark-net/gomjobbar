import { db } from '@/db/client';
import { logger } from '@/utils/logger';
import { LinkedInProfile } from '@/types';
import { DSPyModuleFactory } from '@/dspy';
import { config } from '@/utils/config';
import { 
  serializeArray, 
  parseArray, 
  addToJsonArray, 
  formatExperienceForClient 
} from '@/utils/db-helpers';

export class ExperienceJournalService {
  private dspyFactory: DSPyModuleFactory;

  constructor() {
    this.dspyFactory = new DSPyModuleFactory(config.dspy);
  }

  async createUserProfile(email: string, name: string): Promise<string> {
    try {
      const user = await db.user.create({
        data: { email, name },
      });

      logger.info('User profile created', { userId: user.id, email, name });
      return user.id;
    } catch (error) {
      logger.error('Failed to create user profile', { error, email, name });
      // Re-throw the original error to preserve Prisma error codes for proper handling upstream
      throw error;
    }
  }

  async importLinkedInProfile(userId: string, rawProfileData: string, profileUrl?: string): Promise<void> {
    try {
      // Parse LinkedIn profile using DSPy
      const parseModule = this.dspyFactory.createParseLinkedInProfile();
      const parsedProfile = await (parseModule as any).executeWithCache({ rawProfileData, profileUrl });

      // Store in experience journal
      await this.storeProfileData(userId, parsedProfile);

      logger.info('LinkedIn profile imported successfully', { 
        userId, 
        experienceCount: parsedProfile.experiences.length,
        skillsCount: parsedProfile.skills.length 
      });
    } catch (error) {
      logger.error('Failed to import LinkedIn profile', { error, userId });
      throw new Error('Failed to import LinkedIn profile');
    }
  }

  private async storeProfileData(userId: string, profile: LinkedInProfile): Promise<void> {
    // Store experiences
    for (const exp of profile.experiences) {
      await db.experience.create({
        data: {
          userId,
          title: exp.title,
          company: exp.company,
          location: exp.location,
          startDate: new Date(exp.startDate),
          endDate: exp.endDate ? new Date(exp.endDate) : null,
          current: exp.current,
          description: exp.description,
          achievements: serializeArray([]), // Will be populated later through refinement
          skills: serializeArray([]), // Will be extracted and categorized
        },
      });
    }

    // Store education
    for (const edu of profile.education) {
      await db.education.create({
        data: {
          userId,
          institution: edu.institution,
          degree: edu.degree,
          field: edu.field,
          startDate: new Date(edu.startDate),
          endDate: edu.endDate ? new Date(edu.endDate) : null,
        },
      });
    }

    // Store skills
    for (const skillName of profile.skills) {
      await db.skill.upsert({
        where: { userId_name: { userId, name: skillName } },
        update: {
          lastUsed: new Date(),
        },
        create: {
          userId,
          name: skillName,
          category: 'general', // Will be categorized later
          proficiency: 'intermediate', // Will be assessed later
          lastUsed: new Date(),
        },
      });
    }
  }

  async getUserExperiences(userId: string): Promise<any[]> {
    try {
      const experiences = await db.experience.findMany({
        where: { userId },
        orderBy: { startDate: 'desc' },
      });

      return experiences.map(formatExperienceForClient);
    } catch (error) {
      logger.error('Failed to get user experiences', { error, userId });
      throw new Error('Failed to retrieve user experiences');
    }
  }

  async getUserSkills(userId: string): Promise<any[]> {
    try {
      const skills = await db.skill.findMany({
        where: { userId },
        orderBy: { name: 'asc' },
      });

      return skills;
    } catch (error) {
      logger.error('Failed to get user skills', { error, userId });
      throw new Error('Failed to retrieve user skills');
    }
  }

  async getUserEducation(userId: string): Promise<any[]> {
    try {
      const education = await db.education.findMany({
        where: { userId },
        orderBy: { startDate: 'desc' },
      });

      return education;
    } catch (error) {
      logger.error('Failed to get user education', { error, userId });
      throw new Error('Failed to retrieve user education');
    }
  }

  async updateExperience(experienceId: string, updates: Partial<any>): Promise<void> {
    try {
      await db.experience.update({
        where: { id: experienceId },
        data: updates,
      });

      logger.info('Experience updated', { experienceId });
    } catch (error) {
      logger.error('Failed to update experience', { error, experienceId });
      throw new Error('Failed to update experience');
    }
  }

  async addAchievement(experienceId: string, achievement: string): Promise<void> {
    try {
      const experience = await db.experience.findUnique({
        where: { id: experienceId },
      });

      if (!experience) {
        throw new Error('Experience not found');
      }

      const updatedAchievements = addToJsonArray(experience.achievements, achievement);

      await db.experience.update({
        where: { id: experienceId },
        data: { achievements: updatedAchievements },
      });

      logger.info('Achievement added to experience', { experienceId, achievement });
    } catch (error) {
      logger.error('Failed to add achievement', { error, experienceId });
      throw new Error('Failed to add achievement');
    }
  }

  async updateSkillProficiency(userId: string, skillName: string, proficiency: string): Promise<void> {
    try {
      await db.skill.update({
        where: { userId_name: { userId, name: skillName } },
        data: { proficiency },
      });

      logger.info('Skill proficiency updated', { userId, skillName, proficiency });
    } catch (error) {
      logger.error('Failed to update skill proficiency', { error, userId, skillName });
      throw new Error('Failed to update skill proficiency');
    }
  }

  async getFullUserProfile(userId: string): Promise<any> {
    try {
      const user = await db.user.findUnique({
        where: { id: userId },
        include: {
          experiences: {
            orderBy: { startDate: 'desc' },
          },
          skills: {
            orderBy: { name: 'asc' },
          },
          educations: {
            orderBy: { startDate: 'desc' },
          },
        },
      });

      if (!user) {
        throw new Error('User not found');
      }

      return user;
    } catch (error) {
      logger.error('Failed to get full user profile', { error, userId });
      throw new Error('Failed to retrieve user profile');
    }
  }

  async searchExperiences(userId: string, query: string): Promise<any[]> {
    try {
      const experiences = await db.experience.findMany({
        where: {
          userId,
          OR: [
            { title: { contains: query } },
            { company: { contains: query } },
            { description: { contains: query } },
          ],
        },
        orderBy: { startDate: 'desc' },
      });

      return experiences.map(formatExperienceForClient);
    } catch (error) {
      logger.error('Failed to search experiences', { error, userId, query });
      throw new Error('Failed to search experiences');
    }
  }
}