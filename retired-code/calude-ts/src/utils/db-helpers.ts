/**
 * Database helper utilities for SQLite JSON array handling
 */

/**
 * Serialize an array to JSON string for SQLite storage
 */
export function serializeArray(arr: string[]): string {
  return JSON.stringify(arr || []);
}

/**
 * Parse JSON string back to array from SQLite storage
 */
export function parseArray(jsonStr: string | null): string[] {
  if (!jsonStr) return [];
  
  try {
    const parsed = JSON.parse(jsonStr);
    return Array.isArray(parsed) ? parsed : [];
  } catch (error) {
    console.warn('Failed to parse JSON array, returning empty array:', error);
    return [];
  }
}

/**
 * Add an item to a JSON array field
 */
export function addToJsonArray(jsonStr: string | null, item: string): string {
  const arr = parseArray(jsonStr);
  if (!arr.includes(item)) {
    arr.push(item);
  }
  return serializeArray(arr);
}

/**
 * Remove an item from a JSON array field
 */
export function removeFromJsonArray(jsonStr: string | null, item: string): string {
  const arr = parseArray(jsonStr);
  const filteredArr = arr.filter(i => i !== item);
  return serializeArray(filteredArr);
}

/**
 * Check if a JSON array contains an item
 */
export function jsonArrayIncludes(jsonStr: string | null, item: string): boolean {
  const arr = parseArray(jsonStr);
  return arr.includes(item);
}

/**
 * Convert database experience object with JSON fields to client format
 */
export function formatExperienceForClient(dbExperience: any): any {
  return {
    ...dbExperience,
    achievements: parseArray(dbExperience.achievements),
    skills: parseArray(dbExperience.skills),
  };
}

/**
 * Convert database job posting object with JSON fields to client format
 */
export function formatJobPostingForClient(dbJobPosting: any): any {
  return {
    ...dbJobPosting,
    keywords: parseArray(dbJobPosting.keywords),
  };
}

/**
 * Prepare experience data for database storage
 */
export function formatExperienceForDb(clientExperience: any): any {
  return {
    ...clientExperience,
    achievements: serializeArray(clientExperience.achievements),
    skills: serializeArray(clientExperience.skills),
  };
}

/**
 * Prepare job posting data for database storage
 */
export function formatJobPostingForDb(clientJobPosting: any): any {
  return {
    ...clientJobPosting,
    keywords: serializeArray(clientJobPosting.keywords),
  };
}