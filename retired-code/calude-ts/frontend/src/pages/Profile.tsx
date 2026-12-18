import React, { useState } from 'react';
import { User } from '../types';
import { api } from '../utils/api';
import {
  UserIcon,
  EnvelopeIcon,
  LinkIcon,
  PencilIcon,
} from '@heroicons/react/24/outline';

interface ProfileProps {
  user: User;
  onUserUpdate: (user: User) => void;
}

export function Profile({ user, onUserUpdate }: ProfileProps) {
  const [isEditing, setIsEditing] = useState(false);
  const [formData, setFormData] = useState({
    name: user.name,
    email: user.email,
    linkedinUrl: user.linkedinUrl || '',
  });

  const handleSave = async () => {
    try {
      // Call API to update user
      const response = await api.updateUser(user.id, {
        name: formData.name,
        email: formData.email,
        linkedinUrl: formData.linkedinUrl || undefined,
      });

      if (response.success) {
        // Update user data locally
        const updatedUser = {
          ...user,
          ...formData,
          linkedinUrl: formData.linkedinUrl || undefined,
          updatedAt: new Date().toISOString(),
        };
        onUserUpdate(updatedUser);
        setIsEditing(false);
        alert('Profile updated successfully!');
      } else {
        alert('Failed to update profile. Please try again.');
      }
    } catch (error) {
      console.error('Failed to update profile:', error);
      alert('Failed to update profile. Please try again.');
    }
  };

  const handleCancel = () => {
    setFormData({
      name: user.name,
      email: user.email,
      linkedinUrl: user.linkedinUrl || '',
    });
    setIsEditing(false);
  };

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-semibold text-gray-900">Profile</h1>
        {!isEditing && (
          <button
            onClick={() => setIsEditing(true)}
            className="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md shadow-sm text-white bg-primary-600 hover:bg-primary-700"
          >
            <PencilIcon className="h-4 w-4 mr-2" />
            Edit Profile
          </button>
        )}
      </div>

      {/* Basic Information */}
      <div className="bg-white shadow rounded-lg">
        <div className="px-4 py-5 sm:p-6">
          <h3 className="text-lg leading-6 font-medium text-gray-900 mb-4">
            Basic Information
          </h3>
          
          {isEditing ? (
            <div className="space-y-4">
              <div>
                <label htmlFor="name" className="block text-sm font-medium text-gray-700">
                  Full Name
                </label>
                <input
                  type="text"
                  id="name"
                  value={formData.name}
                  onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
                />
              </div>
              
              <div>
                <label htmlFor="email" className="block text-sm font-medium text-gray-700">
                  Email Address
                </label>
                <input
                  type="email"
                  id="email"
                  value={formData.email}
                  onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
                />
              </div>
              
              <div>
                <label htmlFor="linkedin" className="block text-sm font-medium text-gray-700">
                  LinkedIn Profile
                </label>
                <input
                  type="url"
                  id="linkedin"
                  value={formData.linkedinUrl}
                  onChange={(e) => setFormData({ ...formData, linkedinUrl: e.target.value })}
                  className="mt-1 block w-full border-gray-300 rounded-md shadow-sm focus:ring-primary-500 focus:border-primary-500"
                  placeholder="https://linkedin.com/in/yourprofile"
                />
              </div>
              
              <div className="flex space-x-3">
                <button
                  onClick={handleSave}
                  className="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md shadow-sm text-white bg-primary-600 hover:bg-primary-700"
                >
                  Save Changes
                </button>
                <button
                  onClick={handleCancel}
                  className="inline-flex items-center px-4 py-2 border border-gray-300 text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50"
                >
                  Cancel
                </button>
              </div>
            </div>
          ) : (
            <dl className="grid grid-cols-1 gap-x-4 gap-y-6 sm:grid-cols-2">
              <div>
                <dt className="text-sm font-medium text-gray-500 flex items-center">
                  <UserIcon className="h-4 w-4 mr-1" />
                  Full Name
                </dt>
                <dd className="mt-1 text-sm text-gray-900">{user.name}</dd>
              </div>
              
              <div>
                <dt className="text-sm font-medium text-gray-500 flex items-center">
                  <EnvelopeIcon className="h-4 w-4 mr-1" />
                  Email Address
                </dt>
                <dd className="mt-1 text-sm text-gray-900">{user.email}</dd>
              </div>
              
              {user.linkedinUrl && (
                <div className="sm:col-span-2">
                  <dt className="text-sm font-medium text-gray-500 flex items-center">
                    <LinkIcon className="h-4 w-4 mr-1" />
                    LinkedIn Profile
                  </dt>
                  <dd className="mt-1 text-sm text-gray-900">
                    <a
                      href={user.linkedinUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-primary-600 hover:text-primary-500"
                    >
                      {user.linkedinUrl}
                    </a>
                  </dd>
                </div>
              )}
            </dl>
          )}
        </div>
      </div>

      {/* Experience Section */}
      <div className="bg-white shadow rounded-lg">
        <div className="px-4 py-5 sm:p-6">
          <div className="flex justify-between items-center mb-4">
            <h3 className="text-lg leading-6 font-medium text-gray-900">
              Work Experience
            </h3>
            <button 
              onClick={() => alert('Experience form would open here. You could add:\n\n• Job title and company\n• Employment dates\n• Job description\n• Key achievements\n• Skills used\n\nThis would be saved to your profile and used for resume generation.')}
              className="text-sm text-primary-600 hover:text-primary-500"
            >
              + Add Experience
            </button>
          </div>
          
          {user.experiences && user.experiences.length > 0 ? (
            <div className="space-y-4">
              {user.experiences.map((exp) => (
                <div key={exp.id} className="border-l-4 border-primary-200 pl-4">
                  <h4 className="text-sm font-medium text-gray-900">{exp.title}</h4>
                  <p className="text-sm text-gray-600">{exp.company}</p>
                  <p className="text-xs text-gray-500">
                    {exp.startDate} - {exp.endDate || 'Present'}
                  </p>
                  {exp.description && (
                    <p className="text-sm text-gray-700 mt-2">{exp.description}</p>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-6">
              <p className="text-sm text-gray-500">
                No work experience added yet. Add your first experience to get started.
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Skills Section */}
      <div className="bg-white shadow rounded-lg">
        <div className="px-4 py-5 sm:p-6">
          <div className="flex justify-between items-center mb-4">
            <h3 className="text-lg leading-6 font-medium text-gray-900">
              Skills
            </h3>
            <button 
              onClick={() => alert('Skill form would open here. You could add:\n\n• Skill name (e.g., React, Python, Project Management)\n• Category (Technical, Leadership, Language, etc.)\n• Proficiency level\n• Years of experience\n\nSkills are used for job matching and resume optimization.')}
              className="text-sm text-primary-600 hover:text-primary-500"
            >
              + Add Skill
            </button>
          </div>
          
          {user.skills && user.skills.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {user.skills.map((skill) => (
                <span
                  key={skill.id}
                  className="inline-flex items-center px-3 py-1 rounded-full text-sm font-medium bg-primary-100 text-primary-800"
                >
                  {skill.name}
                </span>
              ))}
            </div>
          ) : (
            <div className="text-center py-6">
              <p className="text-sm text-gray-500">
                No skills added yet. Add your skills to improve job matching.
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Education Section */}
      <div className="bg-white shadow rounded-lg">
        <div className="px-4 py-5 sm:p-6">
          <div className="flex justify-between items-center mb-4">
            <h3 className="text-lg leading-6 font-medium text-gray-900">
              Education
            </h3>
            <button 
              onClick={() => alert('Education form would open here. You could add:\n\n• Degree and field of study\n• Institution name\n• Graduation dates\n• GPA (optional)\n• Relevant coursework\n\nEducation is included in resume generation and job matching.')}
              className="text-sm text-primary-600 hover:text-primary-500"
            >
              + Add Education
            </button>
          </div>
          
          {user.education && user.education.length > 0 ? (
            <div className="space-y-4">
              {user.education.map((edu) => (
                <div key={edu.id} className="border-l-4 border-primary-200 pl-4">
                  <h4 className="text-sm font-medium text-gray-900">
                    {edu.degree} {edu.field && `in ${edu.field}`}
                  </h4>
                  <p className="text-sm text-gray-600">{edu.institution}</p>
                  <p className="text-xs text-gray-500">
                    {edu.startDate} - {edu.endDate || 'Present'}
                  </p>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-center py-6">
              <p className="text-sm text-gray-500">
                No education added yet. Add your educational background.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}