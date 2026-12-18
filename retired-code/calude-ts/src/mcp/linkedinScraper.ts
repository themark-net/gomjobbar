import { BaseMCPTool } from './base';
import { MCPResponse } from '@/types';
import { logger } from '@/utils/logger';
import puppeteer, { Browser } from 'puppeteer';

interface LinkedInScraperParams {
  profileUrl?: string;
  searchQuery?: string;
  jobSearchQuery?: string;
  maxResults?: number;
  headless?: boolean;
}

interface LinkedInProfileData {
  name: string;
  headline?: string;
  location?: string;
  summary?: string;
  experiences: Array<{
    title: string;
    company: string;
    location?: string;
    startDate: string;
    endDate?: string;
    current: boolean;
    description: string;
  }>;
  education: Array<{
    institution: string;
    degree: string;
    field?: string;
    startDate: string;
    endDate?: string;
  }>;
  skills: string[];
}

export class LinkedInScraperTool extends BaseMCPTool {
  name = 'linkedin_scraper';
  version = '1.0.0';
  description = 'LinkedIn profile and job scraping tool using puppeteer';

  private browser: Browser | null = null;

  async execute(params: LinkedInScraperParams): Promise<MCPResponse> {
    return this.executeWithRetry(async () => {
      const { profileUrl, jobSearchQuery, maxResults = 10, headless = true } = params;

      if (!profileUrl && !jobSearchQuery) {
        return this.createErrorResponse('Either profileUrl or jobSearchQuery must be provided');
      }

      try {
        await this.initBrowser(headless);

        if (profileUrl) {
          const profileData = await this.scrapeProfile(profileUrl);
          return this.createSuccessResponse(profileData, { type: 'profile', url: profileUrl });
        }

        if (jobSearchQuery) {
          const jobResults = await this.searchJobs(jobSearchQuery, maxResults);
          return this.createSuccessResponse(jobResults, { type: 'jobs', query: jobSearchQuery });
        }

        return this.createErrorResponse('No valid operation specified');
      } catch (error) {
        logger.error('LinkedIn scraper error', { error: error instanceof Error ? error.message : String(error) });
        return this.createErrorResponse(`Scraping failed: ${error instanceof Error ? error.message : String(error)}`);
      } finally {
        await this.closeBrowser();
      }
    });
  }

  private async initBrowser(headless: boolean): Promise<void> {
    if (!this.browser) {
      this.browser = await puppeteer.launch({
        headless,
        args: [
          '--no-sandbox',
          '--disable-setuid-sandbox',
          '--disable-dev-shm-usage',
          '--disable-accelerated-2d-canvas',
          '--no-first-run',
          '--no-zygote',
          '--disable-gpu'
        ]
      });
    }
  }

  private async closeBrowser(): Promise<void> {
    if (this.browser) {
      await this.browser.close();
      this.browser = null;
    }
  }

  private async scrapeProfile(profileUrl: string): Promise<LinkedInProfileData> {
    if (!this.browser) throw new Error('Browser not initialized');

    const page = await this.browser.newPage();
    
    try {
      // Set user agent to appear more like a real browser
      await page.setUserAgent('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36');
      
      await page.goto(profileUrl, { waitUntil: 'networkidle2', timeout: 30000 });

      // Wait for basic profile elements to load
      await page.waitForSelector('h1', { timeout: 10000 });

      // Extract profile data
      const profileData = await page.evaluate(() => {
        // This is a simplified extraction - real implementation would need more robust selectors
        const getTextContent = (selector: string): string => {
          const element = document.querySelector(selector);
          return element?.textContent?.trim() || '';
        };

        const getAllTextContent = (selector: string): string[] => {
          const elements = document.querySelectorAll(selector);
          return Array.from(elements).map(el => el.textContent?.trim() || '').filter(text => text);
        };

        return {
          name: getTextContent('h1'),
          headline: getTextContent('.text-body-medium'),
          location: getTextContent('.text-body-small.inline.t-black--light.break-words'),
          summary: getTextContent('#about .full-width'),
          experiences: [], // Would need more complex extraction logic
          education: [], // Would need more complex extraction logic
          skills: getAllTextContent('.skill-category-entity__name'), // Simplified selector
        };
      });

      logger.info('LinkedIn profile scraped successfully', { profileUrl, name: profileData.name });
      return profileData as LinkedInProfileData;

    } finally {
      await page.close();
    }
  }

  private async searchJobs(query: string, maxResults: number): Promise<any[]> {
    if (!this.browser) throw new Error('Browser not initialized');

    const page = await this.browser.newPage();

    try {
      const searchUrl = `https://www.linkedin.com/jobs/search/?keywords=${encodeURIComponent(query)}`;
      await page.goto(searchUrl, { waitUntil: 'networkidle2', timeout: 30000 });

      // Wait for job results to load
      await page.waitForSelector('.jobs-search__results-list', { timeout: 10000 });

      // Extract job listings
      const jobs = await page.evaluate((maxResults) => {
        const jobElements = document.querySelectorAll('.base-card');
        const results = [];

        for (let i = 0; i < Math.min(jobElements.length, maxResults); i++) {
          const job = jobElements[i];
          
          const getJobText = (selector: string): string => {
            const element = job.querySelector(selector);
            return element?.textContent?.trim() || '';
          };

          const getJobLink = (selector: string): string => {
            const element = job.querySelector(selector) as HTMLAnchorElement;
            return element?.href || '';
          };

          results.push({
            title: getJobText('.base-search-card__title'),
            company: getJobText('.base-search-card__subtitle'),
            location: getJobText('.job-search-card__location'),
            description: getJobText('.base-search-card__info'),
            url: getJobLink('a'),
            source: 'linkedin',
          });
        }

        return results;
      }, maxResults);

      logger.info('LinkedIn job search completed', { query, resultCount: jobs.length });
      return jobs;

    } finally {
      await page.close();
    }
  }

  async healthCheck(): Promise<MCPResponse> {
    try {
      // Test browser initialization
      await this.initBrowser(true);
      const page = await this.browser!.newPage();
      await page.goto('https://www.linkedin.com', { timeout: 10000 });
      await page.close();
      await this.closeBrowser();

      return this.createSuccessResponse({ status: 'healthy', message: 'LinkedIn scraper is operational' });
    } catch (error) {
      return this.createErrorResponse(`Health check failed: ${error instanceof Error ? error.message : String(error)}`);
    }
  }
}