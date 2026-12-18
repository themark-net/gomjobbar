const API_BASE_URL = '/api';

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = 'ApiError';
  }
}

async function fetchApi(endpoint: string, options: RequestInit = {}) {
  const url = `${API_BASE_URL}${endpoint}`;
  
  const response = await fetch(url, {
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
    ...options,
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new ApiError(response.status, errorText || response.statusText);
  }

  return response.json();
}

export const api = {
  // Auth endpoints
  createUser: (userData: { name: string; email: string; linkedinUrl?: string }) =>
    fetchApi('/auth/users', {
      method: 'POST',
      body: JSON.stringify(userData),
    }),

  getUser: (userId: string) =>
    fetchApi(`/auth/users/${userId}`),

  updateUser: (userId: string, userData: any) =>
    fetchApi(`/auth/users/${userId}`, {
      method: 'PUT',
      body: JSON.stringify(userData),
    }),

  addExperience: (userId: string, experienceData: any) =>
    fetchApi(`/auth/users/${userId}/experiences`, {
      method: 'POST',
      body: JSON.stringify(experienceData),
    }),

  importLinkedInProfile: (userId: string, profileUrl: string) =>
    fetchApi(`/auth/users/${userId}/import-linkedin`, {
      method: 'POST',
      body: JSON.stringify({ profileUrl }),
    }),

  // Jobs endpoints
  getJobs: (params?: { status?: string; limit?: number; offset?: number }) => {
    const query = params ? `?${new URLSearchParams(params).toString()}` : '';
    return fetchApi(`/jobs${query}`);
  },

  getJob: (jobId: string) =>
    fetchApi(`/jobs/${jobId}`),

  createJob: (jobData: any) =>
    fetchApi('/jobs', {
      method: 'POST',
      body: JSON.stringify(jobData),
    }),

  searchJobs: (searchData: { query: string; location?: string; maxResults?: number }) =>
    fetchApi('/jobs/search', {
      method: 'POST',
      body: JSON.stringify(searchData),
    }),

  updateJob: (jobId: string, jobData: any) =>
    fetchApi(`/jobs/${jobId}`, {
      method: 'PUT',
      body: JSON.stringify(jobData),
    }),

  analyzeJob: (jobData: any) =>
    fetchApi('/jobs/analyze', {
      method: 'POST',
      body: JSON.stringify(jobData),
    }),

  analyzeJobForUser: (jobId: string, userId: string) =>
    fetchApi(`/jobs/${jobId}/analyze`, {
      method: 'POST',
      body: JSON.stringify({ userId }),
    }),

  // Resumes endpoints
  getResumes: (userId: string) =>
    fetchApi(`/resumes?userId=${userId}`),

  generateResume: (data: { userId: string; jobId: string }) =>
    fetchApi('/resumes/generate', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  getResume: (resumeId: string) =>
    fetchApi(`/resumes/${resumeId}`),

  // Applications endpoints
  getApplications: (userId: string) =>
    fetchApi(`/applications?userId=${userId}`),

  createApplication: (data: any) =>
    fetchApi('/applications', {
      method: 'POST',
      body: JSON.stringify(data),
    }),

  getApplication: (applicationId: string) =>
    fetchApi(`/applications/${applicationId}`),

  updateApplication: (applicationId: string, data: any) =>
    fetchApi(`/applications/${applicationId}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    }),

  submitApplication: (applicationId: string) =>
    fetchApi(`/applications/${applicationId}/submit`, {
      method: 'POST',
    }),

  // Dashboard endpoints
  getDashboard: (userId: string) =>
    fetchApi(`/dashboard/${userId}`),

  getStats: (userId: string) =>
    fetchApi(`/dashboard/${userId}/stats`),
};