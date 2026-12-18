import React, { useState, useEffect } from 'react';
import { api } from './utils/api';

interface User {
  id: string;
  name: string;
  email: string;
}

// Simple placeholder UI to show what the actual functionality would do
const PlaceholderUI = () => {
  return (
    <div style={{ 
      padding: '20px', 
      maxWidth: '800px', 
      margin: '0 auto',
      fontFamily: 'Arial, sans-serif'
    }}>
      <h1 style={{ color: '#333', textAlign: 'center' }}>GOM JobBar Demo</h1>
      <p style={{ textAlign: 'center', color: '#666', marginBottom: '30px' }}>
        AI-Powered Job Application Assistant
      </p>
      
      <div style={{ 
        backgroundColor: '#f8f9fa', 
        padding: '20px', 
        borderRadius: '8px', 
        marginBottom: '20px' 
      }}>
        <h2>Application Features</h2>
        <ul style={{ paddingLeft: '20px' }}>
          <li>• AI-powered job analysis and match assessment</li>
          <li>• Targeted resume generation for specific positions</li>
          <li>• Auto-application automation using AI tools</li>
          <li>• LinkedIn profile parsing and integration</li>
          <li>• ATS (Applicant Tracking System) optimization</li>
          <li>• Dashboard with job analytics and progress tracking</li>
        </ul>
      </div>
      
      <div style={{ 
        backgroundColor: '#e9f7fe', 
        padding: '20px', 
        borderRadius: '8px', 
        marginBottom: '20px' 
      }}>
        <h2>AI Integration</h2>
        <p>This demo shows how the system would integrate with:</p>
        <ul style={{ paddingLeft: '20px' }}>
          <li>• Claude AI API (Anthropic)</li>
          <li>• Gemini AI API (Google)</li>
          <li>• Local Ollama models (including qwen3-coder:30b)</li>
        </ul>
        <p style={{ marginTop: '15px' }}>
          <strong>Current Configuration:</strong> <br/>
          Ollama integration active with qwen3-coder:30b model
        </p>
      </div>
      
      <div style={{ 
        backgroundColor: '#fff3cd', 
        padding: '20px', 
        borderRadius: '8px' 
      }}>
        <h2>Usage Instructions</h2>
        <ol style={{ paddingLeft: '20px' }}>
          <li>Set environment variables: USE_OLLAMA=true, OLLAMA_MODEL=qwen3-coder:30b</li>
          <li>Ensure Ollama is running: <code>ollama serve</code></li>
          <li>Start the application: <code>npm run dev</code></li>
          <li>Visit: <a href="http://localhost:8080" target="_blank" rel="noopener noreferrer">http://localhost:8080</a></li>
        </ol>
      </div>
      
      <div style={{ textAlign: 'center', marginTop: '30px', color: '#999' }}>
        <p>⚠️ Note: Backend services are not fully implemented in this demo.</p>
        <p>Full functionality requires database setup and server-side implementation.</p>
      </div>
    </div>
  );
};

// The original app logic with placeholder for non-existing APIs  

function App() {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [currentPage, setCurrentPage] = useState('setup');
  const [formData, setFormData] = useState({ name: '', email: '' });
  const [jobs, setJobs] = useState([]);
  const [applications, setApplications] = useState([]);
  const [showProfileEdit, setShowProfileEdit] = useState(false);
  const [showExperienceForm, setShowExperienceForm] = useState(false);
  const [showJobSearch, setShowJobSearch] = useState(false);
  const [profileFormData, setProfileFormData] = useState({ name: '', email: '' });
  const [experienceFormData, setExperienceFormData] = useState({ 
    title: '', company: '', location: '', startDate: '', endDate: '', current: false, description: '', skills: '' 
  });
  const [jobSearchData, setJobSearchData] = useState({ query: '', location: '', maxResults: 20 });
  const [userProfile, setUserProfile] = useState<any>(null);
  const [showDemoMode, setShowDemoMode] = useState(true);

  useEffect(() => {
    const savedUserId = localStorage.getItem('userId');
    if (savedUserId) {
      // Simulate loading user in demo mode
      setTimeout(() => {
        setUser({ id: savedUserId, name: 'Demo User', email: 'demo@example.com' });
        setCurrentPage('dashboard');
        setLoading(false);
        setShowDemoMode(false);
      }, 500);
    } else {
      setLoading(false);
    }
  }, []);

  const loadUser = async (userId: string) => {
    try {
      const response = await api.getUser(userId);
      if (response.success) {
        setUser(response.data);
        setUserProfile(response.data); // Set the full profile data
        setCurrentPage('dashboard');
      }
    } catch (error) {
      localStorage.removeItem('userId');
    } finally {
      setLoading(false);
    }
  };

  const createUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    
    try {
      // Simulate creating user in demo mode
      setTimeout(() => {
        setUser({
          id: 'demo-user-id',
          name: formData.name,
          email: formData.email,
        });
        localStorage.setItem('userId', 'demo-user-id');
        setCurrentPage('dashboard');
        setLoading(false);
        setShowDemoMode(false);
      }, 500);
    } catch (error: any) {
      alert('Demo mode - this would normally create a backend user');
      setLoading(false);
    }
  };

  const loadJobs = async () => {
    try {
      const response = await api.getJobs();
      setJobs(response.data || []);
    } catch (error) {
      console.error('Failed to load jobs:', error);
    }
  };

  const loadApplications = async () => {
    if (!user) return;
    try {
      const response = await api.getApplications(user.id);
      setApplications(response.data || []);
    } catch (error) {
      console.error('Failed to load applications:', error);
    }
  };

  const searchJobs = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) return;
    
    try {
      const response = await api.searchJobs(jobSearchData);
      if (response.success) {
        setJobs(response.data || []);
        setShowJobSearch(false);
        alert(`Found ${response.data?.length || 0} jobs matching your criteria!`);
      }
    } catch (error) {
      alert('Failed to search jobs. Please try again.');
      console.error('Failed to search jobs:', error);
    }
  };

  const addExperience = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) return;
    
    try {
      const experienceData = {
        ...experienceFormData,
        skills: experienceFormData.skills.split(',').map(s => s.trim()).filter(s => s),
        achievements: []
      };
      
      const response = await api.addExperience(user.id, experienceData);
      if (response.success) {
        alert('Experience added successfully!');
        setShowExperienceForm(false);
        setExperienceFormData({ 
          title: '', company: '', location: '', startDate: '', endDate: '', current: false, description: '', skills: '' 
        });
        loadUserProfile(); // Refresh profile
      } else {
        throw new Error(response.error || 'Failed to add experience');
      }
    } catch (error: any) {
      alert('Failed to add experience: ' + (error.message || 'Please try again'));
      console.error('Failed to add experience:', error);
    }
  };

  const updateProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) return;
    
    try {
      const response = await api.updateUser(user.id, profileFormData);
      if (response.success) {
        setUser({ ...user, name: profileFormData.name, email: profileFormData.email });
        setShowProfileEdit(false);
        alert('Profile updated successfully!');
      }
    } catch (error) {
      alert('Failed to update profile. Please try again.');
      console.error('Failed to update profile:', error);
    }
  };

  const loadUserProfile = async () => {
    if (!user) return;
    
    try {
      const response = await api.getUser(user.id);
      if (response.success) {
        setUserProfile(response.data);
      }
    } catch (error) {
      console.error('Failed to load user profile:', error);
    }
  };

  const generateResume = async (jobId?: string) => {
    if (!user) return;
    
    if (!jobId) {
      alert('Please first search for and select a specific job to generate a tailored resume.');
      return;
    }
    
    try {
      const response = await api.generateResume({ userId: user.id, jobId });
      if (response.success) {
        alert('Targeted resume generated successfully! Resume ID: ' + response.data.resumeId);
      } else {
        throw new Error(response.error || 'Resume generation failed');
      }
    } catch (error: any) {
      alert('Failed to generate resume: ' + (error.message || 'Please try again'));
      console.error('Failed to generate resume:', error);
    }
  };

  const importLinkedInProfile = async () => {
    if (!user) return;
    
    try {
      const profileUrl = prompt('Enter your LinkedIn profile URL (e.g., https://linkedin.com/in/yourname):');
      if (!profileUrl) return;
      
      if (!profileUrl.includes('linkedin.com')) {
        alert('Please enter a valid LinkedIn profile URL');
        return;
      }
      
      const response = await api.importLinkedInProfile(user.id, profileUrl);
      if (response.success) {
        alert('LinkedIn profile imported successfully! Your experience data has been added to your profile.');
        loadUserProfile(); // Refresh profile to show imported data
      } else {
        throw new Error(response.error || 'Failed to import LinkedIn profile');
      }
    } catch (error: any) {
      alert('Failed to import LinkedIn profile: ' + (error.message || 'Please try again'));
      console.error('Failed to import LinkedIn profile:', error);
    }
  };

  if (loading) {
    return (
      <div style={{ padding: '20px', textAlign: 'center' }}>
        <h2>Loading Demo...</h2>
      </div>
    );
  }

  // Show placeholder UI to demonstrate system functionality
  if (showDemoMode) {
    return <PlaceholderUI />;
  }

  if (currentPage === 'setup') {
    return (
      <div style={{ padding: '20px', maxWidth: '400px', margin: '0 auto' }}>
        <h1>GOM JobBar Setup</h1>
        <form onSubmit={createUser}>
          <div style={{ marginBottom: '15px' }}>
            <label>Name:</label>
            <input
              type="text"
              value={formData.name}
              onChange={(e) => setFormData({...formData, name: e.target.value})}
              style={{ width: '100%', padding: '8px', marginTop: '5px' }}
              required
            />
          </div>
          <div style={{ marginBottom: '15px' }}>
            <label>Email:</label>
            <input
              type="email"
              value={formData.email}
              onChange={(e) => setFormData({...formData, email: e.target.value})}
              style={{ width: '100%', padding: '8px', marginTop: '5px' }}
              required
            />
          </div>
          <button 
            type="submit" 
            style={{ padding: '10px 20px', backgroundColor: '#007bff', color: 'white', border: 'none', borderRadius: '4px' }}
          >
            Create Profile
          </button>
        </form>
      </div>
    );
  }

  return (
    <div style={{ padding: '20px' }}>
      <nav style={{ borderBottom: '1px solid #ccc', paddingBottom: '10px', marginBottom: '20px' }}>
        <h1 style={{ margin: 0, display: 'inline' }}>GOM JobBar - Welcome {user?.name}</h1>
        <div style={{ marginTop: '10px' }}>
          <button 
            onClick={() => setCurrentPage('dashboard')}
            style={{ 
              marginRight: '10px', 
              padding: '5px 15px', 
              backgroundColor: currentPage === 'dashboard' ? '#007bff' : '#f8f9fa',
              color: currentPage === 'dashboard' ? 'white' : 'black',
              border: '1px solid #ccc',
              borderRadius: '4px'
            }}
          >
            Dashboard
          </button>
          <button 
            onClick={() => {setCurrentPage('jobs'); loadJobs();}}
            style={{ 
              marginRight: '10px', 
              padding: '5px 15px', 
              backgroundColor: currentPage === 'jobs' ? '#007bff' : '#f8f9fa',
              color: currentPage === 'jobs' ? 'white' : 'black',
              border: '1px solid #ccc',
              borderRadius: '4px'
            }}
          >
            Jobs
          </button>
          <button 
            onClick={() => {setCurrentPage('applications'); loadApplications();}}
            style={{ 
              marginRight: '10px', 
              padding: '5px 15px', 
              backgroundColor: currentPage === 'applications' ? '#007bff' : '#f8f9fa',
              color: currentPage === 'applications' ? 'white' : 'black',
              border: '1px solid #ccc',
              borderRadius: '4px'
            }}
          >
            Applications
          </button>
          <button 
            onClick={() => setCurrentPage('profile')}
            style={{ 
              padding: '5px 15px', 
              backgroundColor: currentPage === 'profile' ? '#007bff' : '#f8f9fa',
              color: currentPage === 'profile' ? 'white' : 'black',
              border: '1px solid #ccc',
              borderRadius: '4px'
            }}
          >
            Profile
          </button>
        </div>
      </nav>

      {currentPage === 'dashboard' && (
        <div>
          <h2>Dashboard</h2>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '20px', marginBottom: '30px' }}>
            <div style={{ padding: '20px', border: '1px solid #ddd', borderRadius: '8px', backgroundColor: '#f8f9fa' }}>
              <h3>Jobs Tracked</h3>
              <p style={{ fontSize: '24px', margin: '10px 0' }}>{jobs.length}</p>
            </div>
            <div style={{ padding: '20px', border: '1px solid #ddd', borderRadius: '8px', backgroundColor: '#f8f9fa' }}>
              <h3>Applications</h3>
              <p style={{ fontSize: '24px', margin: '10px 0' }}>{applications.length}</p>
            </div>
          </div>
          <div>
            <h3>Quick Actions</h3>
            <button 
              onClick={() => setShowExperienceForm(true)}
              style={{ marginRight: '10px', padding: '10px 20px', backgroundColor: '#28a745', color: 'white', border: 'none', borderRadius: '4px' }}
            >
              Add Experience
            </button>
            <button 
              onClick={importLinkedInProfile}
              style={{ marginRight: '10px', padding: '10px 20px', backgroundColor: '#0077b5', color: 'white', border: 'none', borderRadius: '4px' }}
            >
              Import LinkedIn
            </button>
            <button 
              onClick={() => {setCurrentPage('jobs'); setShowJobSearch(true);}}
              style={{ marginRight: '10px', padding: '10px 20px', backgroundColor: '#17a2b8', color: 'white', border: 'none', borderRadius: '4px' }}
            >
              Search Jobs
            </button>
            <button 
              onClick={() => alert('Please search for jobs first, then generate targeted resumes for specific positions.')}
              style={{ padding: '10px 20px', backgroundColor: '#6c757d', color: 'white', border: 'none', borderRadius: '4px' }}
            >
              Need Jobs First
            </button>
          </div>
        </div>
      )}

      {currentPage === 'jobs' && (
        <div>
          <h2>Job Opportunities</h2>
          <div style={{ display: 'flex', gap: '10px', marginBottom: '20px' }}>
            <button 
              onClick={() => setShowJobSearch(true)}
              style={{ padding: '8px 16px', backgroundColor: '#007bff', color: 'white', border: 'none', borderRadius: '4px' }}
            >
              🔍 Search Jobs
            </button>
            <button 
              onClick={loadJobs}
              style={{ padding: '8px 16px', backgroundColor: '#6c757d', color: 'white', border: 'none', borderRadius: '4px' }}
            >
              Refresh
            </button>
          </div>
          {jobs.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '40px', backgroundColor: '#f8f9fa', borderRadius: '8px' }}>
              <h3>No Jobs Found</h3>
              <p>Use the Search Jobs feature to find opportunities from job boards based on your skills and preferences.</p>
              <button 
                onClick={() => setShowJobSearch(true)}
                style={{ padding: '10px 20px', backgroundColor: '#007bff', color: 'white', border: 'none', borderRadius: '4px', marginTop: '10px' }}
              >
                Start Job Search
              </button>
            </div>
          ) : (
            <div>
              <p style={{ marginBottom: '20px', color: '#666' }}>
                Found {jobs.length} job opportunities. Click "Generate Resume" to create targeted applications.
              </p>
              {jobs.map((job: any, index: number) => (
                <div key={job.id || index} style={{ padding: '20px', border: '1px solid #ddd', borderRadius: '8px', marginBottom: '15px', backgroundColor: 'white' }}>
                  <h4 style={{ margin: '0 0 10px 0', color: '#333' }}>{job.title || 'Job Title'}</h4>
                  <p><strong>Company:</strong> {job.company || 'Company Name'}</p>
                  <p><strong>Location:</strong> {job.location || 'Remote'}</p>
                  {job.salary && <p><strong>Salary:</strong> {job.salary}</p>}
                  {job.description && (
                    <p style={{ marginTop: '10px' }}>
                      <strong>Description:</strong> {job.description.substring(0, 200)}
                      {job.description.length > 200 ? '...' : ''}
                    </p>
                  )}
                  <div style={{ display: 'flex', gap: '10px', marginTop: '15px' }}>
                    <button 
                      onClick={() => generateResume(job.id)}
                      style={{ padding: '8px 16px', backgroundColor: '#17a2b8', color: 'white', border: 'none', borderRadius: '4px' }}
                    >
                      Generate Resume
                    </button>
                    <button 
                      onClick={() => alert('Application automation would be handled by the AIHawk MCP tool integration.')}
                      style={{ padding: '8px 16px', backgroundColor: '#28a745', color: 'white', border: 'none', borderRadius: '4px' }}
                    >
                      Auto Apply
                    </button>
                    {job.url && (
                      <a 
                        href={job.url} 
                        target="_blank" 
                        rel="noopener noreferrer"
                        style={{ padding: '8px 16px', backgroundColor: '#6c757d', color: 'white', textDecoration: 'none', borderRadius: '4px' }}
                      >
                        View Original
                      </a>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Job Search Modal */}
      {showJobSearch && (
        <div style={{ 
          position: 'fixed', 
          top: 0, 
          left: 0, 
          right: 0, 
          bottom: 0, 
          backgroundColor: 'rgba(0,0,0,0.5)', 
          display: 'flex', 
          alignItems: 'center', 
          justifyContent: 'center',
          zIndex: 1000
        }}>
          <div style={{ 
            backgroundColor: 'white', 
            padding: '30px', 
            borderRadius: '8px', 
            maxWidth: '500px', 
            width: '90%', 
            maxHeight: '80vh', 
            overflow: 'auto'
          }}>
            <h3>Search Jobs</h3>
            <p style={{ color: '#666', marginBottom: '20px' }}>
              Search job boards for opportunities matching your skills and preferences.
            </p>
            <form onSubmit={searchJobs}>
              <div style={{ marginBottom: '15px' }}>
                <label>Search Keywords:</label>
                <input
                  type="text"
                  value={jobSearchData.query}
                  onChange={(e) => setJobSearchData({...jobSearchData, query: e.target.value})}
                  style={{ width: '100%', padding: '8px', marginTop: '5px' }}
                  placeholder="e.g., Software Engineer, React Developer"
                  required
                />
                <small style={{ color: '#666' }}>Job titles, skills, or company names</small>
              </div>
              <div style={{ marginBottom: '15px' }}>
                <label>Location (Optional):</label>
                <input
                  type="text"
                  value={jobSearchData.location}
                  onChange={(e) => setJobSearchData({...jobSearchData, location: e.target.value})}
                  style={{ width: '100%', padding: '8px', marginTop: '5px' }}
                  placeholder="e.g., San Francisco, Remote, New York"
                />
              </div>
              <div style={{ marginBottom: '15px' }}>
                <label>Max Results:</label>
                <select
                  value={jobSearchData.maxResults}
                  onChange={(e) => setJobSearchData({...jobSearchData, maxResults: parseInt(e.target.value)})}
                  style={{ width: '100%', padding: '8px', marginTop: '5px' }}
                >
                  <option value={10}>10 jobs</option>
                  <option value={20}>20 jobs</option>
                  <option value={50}>50 jobs</option>
                </select>
              </div>
              <div style={{ display: 'flex', gap: '10px', justifyContent: 'flex-end' }}>
                <button 
                  type="button" 
                  onClick={() => setShowJobSearch(false)}
                  style={{ padding: '8px 16px', backgroundColor: '#6c757d', color: 'white', border: 'none', borderRadius: '4px' }}
                >
                  Cancel
                </button>
                <button 
                  type="submit" 
                  style={{ padding: '8px 16px', backgroundColor: '#007bff', color: 'white', border: 'none', borderRadius: '4px' }}
                >
                  Search Jobs
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Experience Form Modal */}
      {showExperienceForm && (
        <div style={{ 
          position: 'fixed', 
          top: 0, 
          left: 0, 
          right: 0, 
          bottom: 0, 
          backgroundColor: 'rgba(0,0,0,0.5)', 
          display: 'flex', 
          alignItems: 'center', 
          justifyContent: 'center',
          zIndex: 1000
        }}>
          <div style={{ 
            backgroundColor: 'white', 
            padding: '30px', 
            borderRadius: '8px', 
            maxWidth: '500px', 
            width: '90%', 
            maxHeight: '80vh', 
            overflow: 'auto'
          }}>
            <h3>Add Work Experience</h3>
            <p style={{ color: '#666', marginBottom: '20px' }}>
              Add your professional experience to help generate better job matches and targeted resumes.
            </p>
            <form onSubmit={addExperience}>
              <div style={{ marginBottom: '15px' }}>
                <label>Job Title:</label>
                <input
                  type="text"
                  value={experienceFormData.title}
                  onChange={(e) => setExperienceFormData({...experienceFormData, title: e.target.value})}
                  style={{ width: '100%', padding: '8px', marginTop: '5px' }}
                  placeholder="e.g., Senior Software Engineer"
                  required
                />
              </div>
              <div style={{ marginBottom: '15px' }}>
                <label>Company:</label>
                <input
                  type="text"
                  value={experienceFormData.company}
                  onChange={(e) => setExperienceFormData({...experienceFormData, company: e.target.value})}
                  style={{ width: '100%', padding: '8px', marginTop: '5px' }}
                  placeholder="e.g., Google, Microsoft, Startup Inc"
                  required
                />
              </div>
              <div style={{ marginBottom: '15px' }}>
                <label>Location:</label>
                <input
                  type="text"
                  value={experienceFormData.location}
                  onChange={(e) => setExperienceFormData({...experienceFormData, location: e.target.value})}
                  style={{ width: '100%', padding: '8px', marginTop: '5px' }}
                  placeholder="e.g., San Francisco, CA"
                />
              </div>
              <div style={{ display: 'flex', gap: '15px', marginBottom: '15px' }}>
                <div style={{ flex: 1 }}>
                  <label>Start Date:</label>
                  <input
                    type="month"
                    value={experienceFormData.startDate}
                    onChange={(e) => setExperienceFormData({...experienceFormData, startDate: e.target.value})}
                    style={{ width: '100%', padding: '8px', marginTop: '5px' }}
                    required
                  />
                </div>
                <div style={{ flex: 1 }}>
                  <label>End Date:</label>
                  <input
                    type="month"
                    value={experienceFormData.endDate}
                    onChange={(e) => setExperienceFormData({...experienceFormData, endDate: e.target.value})}
                    style={{ width: '100%', padding: '8px', marginTop: '5px' }}
                    disabled={experienceFormData.current}
                  />
                </div>
              </div>
              <div style={{ marginBottom: '15px' }}>
                <label>
                  <input
                    type="checkbox"
                    checked={experienceFormData.current}
                    onChange={(e) => setExperienceFormData({...experienceFormData, current: e.target.checked, endDate: e.target.checked ? '' : experienceFormData.endDate})}
                    style={{ marginRight: '8px' }}
                  />
                  I currently work here
                </label>
              </div>
              <div style={{ marginBottom: '15px' }}>
                <label>Description:</label>
                <textarea
                  value={experienceFormData.description}
                  onChange={(e) => setExperienceFormData({...experienceFormData, description: e.target.value})}
                  style={{ width: '100%', padding: '8px', marginTop: '5px', minHeight: '100px' }}
                  rows={4}
                  placeholder="Describe your responsibilities and achievements..."
                />
              </div>
              <div style={{ marginBottom: '15px' }}>
                <label>Skills Used:</label>
                <input
                  type="text"
                  value={experienceFormData.skills}
                  onChange={(e) => setExperienceFormData({...experienceFormData, skills: e.target.value})}
                  style={{ width: '100%', padding: '8px', marginTop: '5px' }}
                  placeholder="e.g., JavaScript, React, Node.js, AWS (comma-separated)"
                />
                <small style={{ color: '#666' }}>These skills will be used for job matching</small>
              </div>
              <div style={{ display: 'flex', gap: '10px', justifyContent: 'flex-end' }}>
                <button 
                  type="button" 
                  onClick={() => {
                    setShowExperienceForm(false);
                    setExperienceFormData({ title: '', company: '', location: '', startDate: '', endDate: '', current: false, description: '', skills: '' });
                  }}
                  style={{ padding: '8px 16px', backgroundColor: '#6c757d', color: 'white', border: 'none', borderRadius: '4px' }}
                >
                  Cancel
                </button>
                <button 
                  type="submit" 
                  style={{ padding: '8px 16px', backgroundColor: '#28a745', color: 'white', border: 'none', borderRadius: '4px' }}
                >
                  Add Experience
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {currentPage === 'applications' && (
        <div>
          <h2>My Applications</h2>
          {applications.length === 0 ? (
            <p>No applications yet. Applications from the API will appear here.</p>
          ) : (
            <div>
              {applications.map((app: any, index: number) => (
                <div key={index} style={{ padding: '15px', border: '1px solid #ddd', borderRadius: '8px', marginBottom: '15px' }}>
                  <h4>Application #{app.id || index + 1}</h4>
                  <p><strong>Status:</strong> {app.status || 'Unknown'}</p>
                  <p><strong>Applied:</strong> {app.submittedAt ? new Date(app.submittedAt).toLocaleDateString() : 'Draft'}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {currentPage === 'profile' && (
        <div>
          <h2>Professional Profile</h2>
          <div style={{ display: 'flex', gap: '20px' }}>
            <div style={{ flex: 1 }}>
              <h3>Basic Information</h3>
              <div style={{ padding: '20px', border: '1px solid #ddd', borderRadius: '8px', marginBottom: '20px' }}>
                <p><strong>Name:</strong> {user?.name}</p>
                <p><strong>Email:</strong> {user?.email}</p>
                <button 
                  onClick={() => {
                    setProfileFormData({ name: user?.name || '', email: user?.email || '' });
                    setShowProfileEdit(true);
                  }}
                  style={{ padding: '8px 16px', backgroundColor: '#007bff', color: 'white', border: 'none', borderRadius: '4px', marginTop: '10px' }}
                >
                  Edit Basic Info
                </button>
              </div>

              <h3>Professional Experience</h3>
              <div style={{ padding: '20px', border: '1px solid #ddd', borderRadius: '8px', marginBottom: '20px' }}>
                {userProfile?.experiences?.length > 0 ? (
                  userProfile.experiences.map((exp: any, index: number) => {
                    let skills: string[] = [];
                    let achievements: string[] = [];
                    
                    try {
                      skills = typeof exp.skills === 'string' ? JSON.parse(exp.skills) : exp.skills || [];
                      achievements = typeof exp.achievements === 'string' ? JSON.parse(exp.achievements) : exp.achievements || [];
                    } catch (e) {
                      console.error('Error parsing experience data:', e);
                    }
                    
                    return (
                      <div key={index} style={{ marginBottom: '15px', paddingBottom: '15px', borderBottom: index < userProfile.experiences.length - 1 ? '1px solid #eee' : 'none' }}>
                        <h4 style={{ margin: '0 0 5px 0' }}>{exp.title}</h4>
                        <p style={{ margin: '0 0 5px 0', color: '#666' }}>{exp.company} • {exp.location}</p>
                        <p style={{ margin: '0 0 5px 0', fontSize: '14px', color: '#888' }}>
                          {new Date(exp.startDate).toLocaleDateString('en-US', { year: 'numeric', month: 'short' })} - {exp.endDate ? new Date(exp.endDate).toLocaleDateString('en-US', { year: 'numeric', month: 'short' }) : 'Present'}
                        </p>
                        <p style={{ margin: '5px 0' }}>{exp.description}</p>
                        {skills.length > 0 && (
                          <div style={{ marginTop: '8px' }}>
                            <strong style={{ fontSize: '14px', color: '#333' }}>Skills: </strong>
                            <span style={{ fontSize: '14px', color: '#666' }}>{skills.join(', ')}</span>
                          </div>
                        )}
                        {achievements.length > 0 && (
                          <div style={{ marginTop: '8px' }}>
                            <strong style={{ fontSize: '14px', color: '#333' }}>Achievements: </strong>
                            <span style={{ fontSize: '14px', color: '#666' }}>{achievements.join(', ')}</span>
                          </div>
                        )}
                      </div>
                    );
                  })
                ) : (
                  <p style={{ color: '#666', fontStyle: 'italic' }}>No experience added yet. Add your work experience to help generate better job matches.</p>
                )}
                <div style={{ display: 'flex', gap: '10px', marginTop: '15px' }}>
                  <button 
                    onClick={() => setShowExperienceForm(true)}
                    style={{ padding: '8px 16px', backgroundColor: '#28a745', color: 'white', border: 'none', borderRadius: '4px' }}
                  >
                    Add Experience
                  </button>
                  <button 
                    onClick={importLinkedInProfile}
                    style={{ padding: '8px 16px', backgroundColor: '#0077b5', color: 'white', border: 'none', borderRadius: '4px' }}
                  >
                    Import from LinkedIn
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Profile Edit Modal */}
      {showProfileEdit && (
        <div style={{ 
          position: 'fixed', 
          top: 0, 
          left: 0, 
          right: 0, 
          bottom: 0, 
          backgroundColor: 'rgba(0,0,0,0.5)', 
          display: 'flex', 
          alignItems: 'center', 
          justifyContent: 'center',
          zIndex: 1000
        }}>
          <div style={{ 
            backgroundColor: 'white', 
            padding: '30px', 
            borderRadius: '8px', 
            maxWidth: '400px', 
            width: '90%'
          }}>
            <h3>Edit Profile</h3>
            <form onSubmit={updateProfile}>
              <div style={{ marginBottom: '15px' }}>
                <label>Name:</label>
                <input
                  type="text"
                  value={profileFormData.name}
                  onChange={(e) => setProfileFormData({...profileFormData, name: e.target.value})}
                  style={{ width: '100%', padding: '8px', marginTop: '5px' }}
                  required
                />
              </div>
              <div style={{ marginBottom: '15px' }}>
                <label>Email:</label>
                <input
                  type="email"
                  value={profileFormData.email}
                  onChange={(e) => setProfileFormData({...profileFormData, email: e.target.value})}
                  style={{ width: '100%', padding: '8px', marginTop: '5px' }}
                  required
                />
              </div>
              <div style={{ display: 'flex', gap: '10px', justifyContent: 'flex-end' }}>
                <button 
                  type="button" 
                  onClick={() => setShowProfileEdit(false)}
                  style={{ padding: '8px 16px', backgroundColor: '#6c757d', color: 'white', border: 'none', borderRadius: '4px' }}
                >
                  Cancel
                </button>
                <button 
                  type="submit" 
                  style={{ padding: '8px 16px', backgroundColor: '#007bff', color: 'white', border: 'none', borderRadius: '4px' }}
                >
                  Update Profile
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;