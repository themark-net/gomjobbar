export interface User {
  id: string;
  name: string;
  email: string;
  linkedinUrl?: string;
  skills: Skill[];
  experiences: Experience[];
  education: Education[];
  createdAt: string;
  updatedAt: string;
}

export interface Experience {
  id: string;
  title: string;
  company: string;
  location?: string;
  startDate: string;
  endDate?: string;
  description: string;
  achievements: string[];
  skills: string[];
}

export interface Skill {
  id: string;
  name: string;
  category: string;
  proficiency: 'beginner' | 'intermediate' | 'advanced' | 'expert';
}

export interface Education {
  id: string;
  degree: string;
  field?: string;
  institution: string;
  location?: string;
  startDate: string;
  endDate?: string;
  gpa?: number;
}

export interface Job {
  id: string;
  title: string;
  company: string;
  location?: string;
  description: string;
  requirements: string[];
  url?: string;
  salary?: {
    min?: number;
    max?: number;
    currency: string;
  };
  fitScore?: number;
  atsScore?: number;
  status: 'discovered' | 'analyzing' | 'interested' | 'applied' | 'interviewing' | 'rejected' | 'accepted';
  appliedAt?: string;
  createdAt: string;
}

export interface Application {
  id: string;
  jobId: string;
  userId: string;
  status: 'draft' | 'submitted' | 'under_review' | 'interviewing' | 'rejected' | 'accepted';
  resumeVersion: string;
  coverLetter?: string;
  customAnswers: Array<{
    question: string;
    answer: string;
  }>;
  submittedAt?: string;
  createdAt: string;
}

export interface Resume {
  id: string;
  userId: string;
  jobId?: string;
  version: string;
  content: any; // JSON content for reactive-resume
  pdfUrl?: string;
  createdAt: string;
}