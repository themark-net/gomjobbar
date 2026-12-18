import React, { useState, useEffect } from 'react';
import { User, Application } from '../types';
import { api } from '../utils/api';
import {
  DocumentTextIcon,
  ClockIcon,
  CheckCircleIcon,
  XCircleIcon,
} from '@heroicons/react/24/outline';

interface ApplicationsProps {
  user: User;
}

export function Applications({ user }: ApplicationsProps) {
  const [applications, setApplications] = useState<Application[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('all');

  useEffect(() => {
    loadApplications();
  }, [user.id]);

  const loadApplications = async () => {
    try {
      const response = await api.getApplications(user.id);
      if (response.success && response.data) {
        // If no applications from API, show sample data for demo
        if (response.data.length === 0) {
          setApplications([
            {
              id: '1',
              jobId: '1',
              userId: user.id,
              status: 'submitted',
              resumeVersion: 'v1.2',
              coverLetter: 'Dear Hiring Manager, I am writing to express my strong interest in the Senior Software Engineer position at TechCorp. With my background in React and TypeScript, I believe I would be a valuable addition to your team...',
              customAnswers: [
                {
                  question: 'Why do you want to work at TechCorp?',
                  answer: 'I am excited about TechCorp\'s mission to build innovative solutions that make a real impact. Your commitment to cutting-edge technology and collaborative culture aligns perfectly with my career goals.',
                },
                {
                  question: 'Describe your experience with React',
                  answer: 'I have over 5 years of experience building complex React applications, including state management with Redux, testing with Jest, and performance optimization techniques.',
                },
              ],
              submittedAt: new Date(Date.now() - 2 * 24 * 60 * 60 * 1000).toISOString(),
              createdAt: new Date(Date.now() - 3 * 24 * 60 * 60 * 1000).toISOString(),
            },
            {
              id: '2',
              jobId: '2',
              userId: user.id,
              status: 'interviewing',
              resumeVersion: 'v1.3',
              customAnswers: [
                {
                  question: 'What interests you about remote work?',
                  answer: 'Remote work allows me to maintain better work-life balance while contributing to a global team. I have excellent communication skills and experience with remote collaboration tools.',
                },
              ],
              submittedAt: new Date(Date.now() - 5 * 24 * 60 * 60 * 1000).toISOString(),
              createdAt: new Date(Date.now() - 6 * 24 * 60 * 60 * 1000).toISOString(),
            },
            {
              id: '3',
              jobId: '3',
              userId: user.id,
              status: 'draft',
              resumeVersion: 'v1.1',
              customAnswers: [],
              createdAt: new Date(Date.now() - 1 * 24 * 60 * 60 * 1000).toISOString(),
            },
          ]);
        } else {
          setApplications(response.data);
        }
      }
    } catch (error) {
      console.error('Failed to load applications:', error);
    } finally {
      setLoading(false);
    }
  };

  const filteredApplications = applications.filter((app) => {
    return statusFilter === 'all' || app.status === statusFilter;
  });

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'draft':
        return <DocumentTextIcon className="h-5 w-5 text-gray-400" />;
      case 'submitted':
      case 'under_review':
        return <ClockIcon className="h-5 w-5 text-yellow-500" />;
      case 'interviewing':
        return <CheckCircleIcon className="h-5 w-5 text-blue-500" />;
      case 'accepted':
        return <CheckCircleIcon className="h-5 w-5 text-green-500" />;
      case 'rejected':
        return <XCircleIcon className="h-5 w-5 text-red-500" />;
      default:
        return <DocumentTextIcon className="h-5 w-5 text-gray-400" />;
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'draft':
        return 'bg-gray-100 text-gray-800';
      case 'submitted':
      case 'under_review':
        return 'bg-yellow-100 text-yellow-800';
      case 'interviewing':
        return 'bg-blue-100 text-blue-800';
      case 'accepted':
        return 'bg-green-100 text-green-800';
      case 'rejected':
        return 'bg-red-100 text-red-800';
      default:
        return 'bg-gray-100 text-gray-800';
    }
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="animate-pulse">
          <div className="h-8 bg-gray-200 rounded w-1/4 mb-6"></div>
          {[...Array(3)].map((_, i) => (
            <div key={i} className="bg-white p-6 rounded-lg shadow h-32"></div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-semibold text-gray-900">Applications</h1>
        <div className="text-sm text-gray-500">
          {applications.length} total applications
        </div>
      </div>

      {/* Filters */}
      <div className="bg-white p-4 rounded-lg shadow">
        <div className="flex space-x-4">
          <div>
            <label htmlFor="status" className="block text-sm font-medium text-gray-700 mb-1">
              Filter by Status
            </label>
            <select
              id="status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="block w-full border-gray-300 rounded-md focus:ring-primary-500 focus:border-primary-500"
            >
              <option value="all">All Statuses</option>
              <option value="draft">Draft</option>
              <option value="submitted">Submitted</option>
              <option value="under_review">Under Review</option>
              <option value="interviewing">Interviewing</option>
              <option value="accepted">Accepted</option>
              <option value="rejected">Rejected</option>
            </select>
          </div>
        </div>
      </div>

      {/* Applications List */}
      <div className="space-y-4">
        {filteredApplications.length > 0 ? (
          filteredApplications.map((application) => (
            <div key={application.id} className="bg-white p-6 rounded-lg shadow hover:shadow-md transition-shadow">
              <div className="flex justify-between items-start">
                <div className="flex-1">
                  <div className="flex items-center">
                    {getStatusIcon(application.status)}
                    <div className="ml-3">
                      <h3 className="text-lg font-medium text-gray-900">
                        Application #{application.id.slice(0, 8)}
                      </h3>
                      <p className="text-sm text-gray-600">
                        Job ID: {application.jobId} • Resume: {application.resumeVersion}
                      </p>
                    </div>
                  </div>

                  <div className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <dt className="text-sm font-medium text-gray-500">Status</dt>
                      <dd className="mt-1">
                        <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${getStatusColor(application.status)}`}>
                          {application.status.replace('_', ' ')}
                        </span>
                      </dd>
                    </div>

                    <div>
                      <dt className="text-sm font-medium text-gray-500">
                        {application.submittedAt ? 'Submitted' : 'Created'}
                      </dt>
                      <dd className="mt-1 text-sm text-gray-900">
                        {new Date(
                          application.submittedAt || application.createdAt
                        ).toLocaleDateString('en-US', {
                          year: 'numeric',
                          month: 'short',
                          day: 'numeric',
                          hour: '2-digit',
                          minute: '2-digit',
                        })}
                      </dd>
                    </div>

                    {application.coverLetter && (
                      <div className="sm:col-span-2">
                        <dt className="text-sm font-medium text-gray-500">Cover Letter</dt>
                        <dd className="mt-1 text-sm text-gray-900">
                          <div className="bg-gray-50 rounded-md p-3">
                            <p className="line-clamp-3">
                              {application.coverLetter}
                            </p>
                          </div>
                        </dd>
                      </div>
                    )}

                    {application.customAnswers && application.customAnswers.length > 0 && (
                      <div className="sm:col-span-2">
                        <dt className="text-sm font-medium text-gray-500">Custom Questions</dt>
                        <dd className="mt-1">
                          <div className="space-y-3">
                            {application.customAnswers.map((qa, index) => (
                              <div key={index} className="bg-gray-50 rounded-md p-3">
                                <p className="text-sm font-medium text-gray-900 mb-1">
                                  {qa.question}
                                </p>
                                <p className="text-sm text-gray-700 line-clamp-2">
                                  {qa.answer}
                                </p>
                              </div>
                            ))}
                          </div>
                        </dd>
                      </div>
                    )}
                  </div>
                </div>
              </div>

              <div className="mt-6 flex space-x-3">
                <button 
                  onClick={() => alert(`Application Details:\n\nJob ID: ${application.jobId}\nStatus: ${application.status}\nResume Version: ${application.resumeVersion}\n\n${application.coverLetter ? 'Cover Letter: ' + application.coverLetter.substring(0, 100) + '...' : 'No cover letter'}`)}
                  className="text-sm bg-primary-600 text-white px-3 py-1 rounded hover:bg-primary-700"
                >
                  View Details
                </button>
                
                {application.status === 'draft' && (
                  <>
                    <button 
                      onClick={() => {
                        const updatedApplications = applications.map(app => 
                          app.id === application.id 
                            ? { ...app, status: 'submitted', submittedAt: new Date().toISOString() }
                            : app
                        );
                        setApplications(updatedApplications);
                        alert('Application submitted successfully!');
                      }}
                      className="text-sm bg-green-600 text-white px-3 py-1 rounded hover:bg-green-700"
                    >
                      Submit Application
                    </button>
                    <button 
                      onClick={() => alert('Application editing interface would open here. You could modify your answers, upload a different resume, or update your cover letter.')}
                      className="text-sm text-gray-600 px-3 py-1 border border-gray-300 rounded hover:bg-gray-50"
                    >
                      Edit
                    </button>
                  </>
                )}

                {application.status === 'submitted' && (
                  <button 
                    onClick={() => {
                      if (confirm('Are you sure you want to withdraw this application?')) {
                        const updatedApplications = applications.map(app => 
                          app.id === application.id 
                            ? { ...app, status: 'withdrawn' }
                            : app
                        );
                        setApplications(updatedApplications);
                        alert('Application withdrawn successfully.');
                      }
                    }}
                    className="text-sm text-gray-600 px-3 py-1 border border-gray-300 rounded hover:bg-gray-50"
                  >
                    Withdraw
                  </button>
                )}

                <button 
                  onClick={() => alert(`Downloading resume version ${application.resumeVersion} for this application...`)}
                  className="text-sm text-gray-600 px-3 py-1 border border-gray-300 rounded hover:bg-gray-50"
                >
                  Download Resume
                </button>
              </div>
            </div>
          ))
        ) : (
          <div className="text-center py-12">
            <DocumentTextIcon className="mx-auto h-12 w-12 text-gray-400" />
            <h3 className="mt-2 text-sm font-medium text-gray-900">
              No applications found
            </h3>
            <p className="mt-1 text-sm text-gray-500">
              {statusFilter !== 'all'
                ? 'Try adjusting your filter.'
                : 'Start applying to jobs to see your applications here.'}
            </p>
          </div>
        )}
      </div>
    </div>
  );
}