import React, { useState, useEffect } from 'react';
import { User, Job } from '../types';
import { api } from '../utils/api';
import { JobForm } from '../components/JobForm';
import {
  PlusIcon,
  MagnifyingGlassIcon,
  MapPinIcon,
  CurrencyDollarIcon,
} from '@heroicons/react/24/outline';

interface JobsProps {
  user: User;
}

export function Jobs({ user }: JobsProps) {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [showJobForm, setShowJobForm] = useState(false);

  useEffect(() => {
    loadJobs();
  }, []);

  const loadJobs = async () => {
    try {
      const response = await api.getJobs();
      if (response.success && response.data) {
        // If no jobs from API, show sample data for demo
        if (response.data.length === 0) {
          setJobs([
            {
              id: '1',
              title: 'Senior Software Engineer',
              company: 'TechCorp Inc.',
              location: 'San Francisco, CA',
              description: 'Join our team to build cutting-edge web applications using React, TypeScript, and Node.js. You will work on challenging problems and help shape our technical direction.',
              requirements: ['React', 'TypeScript', 'Node.js', '5+ years experience'],
              url: 'https://example.com/job/1',
              fitScore: 85,
              atsScore: 78,
              status: 'interested',
              createdAt: new Date().toISOString(),
            },
            {
              id: '2',
              title: 'Full Stack Developer',
              company: 'StartupXYZ',
              location: 'Remote',
              description: 'Build scalable applications for our growing platform. Work with Python backend and React frontend in a fast-paced startup environment.',
              requirements: ['Python', 'React', 'PostgreSQL', '3+ years experience'],
              salary: { min: 80000, max: 120000, currency: 'USD' },
              fitScore: 92,
              atsScore: 85,
              status: 'applied',
              appliedAt: new Date().toISOString(),
              createdAt: new Date().toISOString(),
            },
          ]);
        } else {
          setJobs(response.data);
        }
      }
    } catch (error) {
      console.error('Failed to load jobs:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleJobCreated = () => {
    loadJobs(); // Reload jobs after creating a new one
  };

  const filteredJobs = jobs.filter((job) => {
    const matchesSearch = 
      job.title.toLowerCase().includes(searchTerm.toLowerCase()) ||
      job.company.toLowerCase().includes(searchTerm.toLowerCase());
    
    const matchesStatus = statusFilter === 'all' || job.status === statusFilter;
    
    return matchesSearch && matchesStatus;
  });

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'interested':
        return 'bg-yellow-100 text-yellow-800';
      case 'applied':
        return 'bg-blue-100 text-blue-800';
      case 'interviewing':
        return 'bg-purple-100 text-purple-800';
      case 'rejected':
        return 'bg-red-100 text-red-800';
      case 'accepted':
        return 'bg-green-100 text-green-800';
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
        <h1 className="text-2xl font-semibold text-gray-900">Job Opportunities</h1>
        <button 
          onClick={() => setShowJobForm(true)}
          className="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md shadow-sm text-white bg-primary-600 hover:bg-primary-700"
        >
          <PlusIcon className="h-4 w-4 mr-2" />
          Add Job
        </button>
      </div>

      {/* Filters */}
      <div className="bg-white p-4 rounded-lg shadow">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="search" className="block text-sm font-medium text-gray-700 mb-1">
              Search Jobs
            </label>
            <div className="relative">
              <MagnifyingGlassIcon className="h-5 w-5 absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400" />
              <input
                id="search"
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="pl-10 block w-full border-gray-300 rounded-md focus:ring-primary-500 focus:border-primary-500"
                placeholder="Search by title or company..."
              />
            </div>
          </div>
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
              <option value="discovered">Discovered</option>
              <option value="interested">Interested</option>
              <option value="applied">Applied</option>
              <option value="interviewing">Interviewing</option>
              <option value="rejected">Rejected</option>
              <option value="accepted">Accepted</option>
            </select>
          </div>
        </div>
      </div>

      {/* Job Form Modal */}
      {showJobForm && (
        <JobForm 
          onClose={() => setShowJobForm(false)}
          onJobCreated={handleJobCreated}
        />
      )}

      {/* Jobs List */}
      <div className="space-y-4">
        {filteredJobs.length > 0 ? (
          filteredJobs.map((job) => (
            <div key={job.id} className="bg-white p-6 rounded-lg shadow hover:shadow-md transition-shadow">
              <div className="flex justify-between items-start">
                <div className="flex-1">
                  <div className="flex items-center justify-between">
                    <h3 className="text-lg font-medium text-gray-900">{job.title}</h3>
                    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${getStatusColor(job.status)}`}>
                      {job.status}
                    </span>
                  </div>
                  <p className="text-sm text-gray-600 mt-1">{job.company}</p>
                  
                  <div className="flex items-center space-x-4 mt-2 text-sm text-gray-500">
                    {job.location && (
                      <div className="flex items-center">
                        <MapPinIcon className="h-4 w-4 mr-1" />
                        {job.location}
                      </div>
                    )}
                    {job.salary && (
                      <div className="flex items-center">
                        <CurrencyDollarIcon className="h-4 w-4 mr-1" />
                        ${job.salary.min?.toLocaleString()} - ${job.salary.max?.toLocaleString()}
                      </div>
                    )}
                  </div>

                  <p className="text-sm text-gray-700 mt-3 line-clamp-2">
                    {job.description}
                  </p>

                  {job.requirements && job.requirements.length > 0 && (
                    <div className="mt-3">
                      <div className="flex flex-wrap gap-2">
                        {job.requirements.slice(0, 5).map((req, index) => (
                          <span
                            key={index}
                            className="inline-flex items-center px-2 py-1 rounded text-xs font-medium bg-gray-100 text-gray-800"
                          >
                            {req}
                          </span>
                        ))}
                        {job.requirements.length > 5 && (
                          <span className="text-xs text-gray-500">
                            +{job.requirements.length - 5} more
                          </span>
                        )}
                      </div>
                    </div>
                  )}

                  {(job.fitScore || job.atsScore) && (
                    <div className="mt-4 grid grid-cols-2 gap-4">
                      {job.fitScore && (
                        <div>
                          <div className="text-xs text-gray-500">Fit Score</div>
                          <div className="flex items-center">
                            <div className="w-16 bg-gray-200 rounded-full h-2 mr-2">
                              <div
                                className="bg-green-500 h-2 rounded-full"
                                style={{ width: `${job.fitScore}%` }}
                              ></div>
                            </div>
                            <span className="text-sm font-medium">{job.fitScore}%</span>
                          </div>
                        </div>
                      )}
                      {job.atsScore && (
                        <div>
                          <div className="text-xs text-gray-500">ATS Score</div>
                          <div className="flex items-center">
                            <div className="w-16 bg-gray-200 rounded-full h-2 mr-2">
                              <div
                                className="bg-blue-500 h-2 rounded-full"
                                style={{ width: `${job.atsScore}%` }}
                              ></div>
                            </div>
                            <span className="text-sm font-medium">{job.atsScore}%</span>
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>

              <div className="mt-4 flex space-x-3">
                <button 
                  onClick={() => job.url ? window.open(job.url, '_blank') : alert('No URL available for this job')}
                  className="text-sm bg-primary-600 text-white px-3 py-1 rounded hover:bg-primary-700"
                >
                  View Details
                </button>
                {job.status !== 'applied' && (
                  <button 
                    onClick={() => alert(`Starting application process for ${job.title} at ${job.company}`)}
                    className="text-sm bg-green-600 text-white px-3 py-1 rounded hover:bg-green-700"
                  >
                    Apply Now
                  </button>
                )}
                <button 
                  onClick={() => alert('Resume generation coming soon! This will create a tailored resume for this specific job.')}
                  className="text-sm text-gray-600 px-3 py-1 border border-gray-300 rounded hover:bg-gray-50"
                >
                  Generate Resume
                </button>
              </div>
            </div>
          ))
        ) : (
          <div className="text-center py-12">
            <MagnifyingGlassIcon className="mx-auto h-12 w-12 text-gray-400" />
            <h3 className="mt-2 text-sm font-medium text-gray-900">No jobs found</h3>
            <p className="mt-1 text-sm text-gray-500">
              {searchTerm || statusFilter !== 'all'
                ? 'Try adjusting your search filters.'
                : 'Add your first job opportunity to get started.'}
            </p>
          </div>
        )}
      </div>
    </div>
  );
}