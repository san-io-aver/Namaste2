// src/components/IcdMapper.tsx

import React, { useState } from 'react';
// This path might need to be adjusted to '@/types' to match your project's style
import { ApiResponse, IcdMatch } from '../types';

const API_BASE_URL = 'http://127.0.0.1:8000';

export const IcdMapper: React.FC = () => {
  const [query, setQuery] = useState<string>('');
  const [results, setResults] = useState<IcdMatch[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
 
  const handleMapTerm = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    setIsLoading(true);
    setError(null);
    setResults([]);
    try {
      const response = await fetch(`${API_BASE_URL}/api/map-term`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: query }),
      });
      if (!response.ok) {
        throw new Error(`HTTP error! Status: ${response.status}`);
      }
      const data: ApiResponse = await response.json();
      if (data.error) {
        setError(data.error);
      } else {
        setResults(data.matches);
      }
    } catch (err: any) {
      console.error("Failed to fetch mapping:", err);
      setError(err.message || 'An unexpected error occurred.');
    } finally {
      setIsLoading(false);
    }
  };

  // --- Start of Changed Section (Added Tailwind CSS classes) ---
  return (
    // Added text-white to make all text in this div white by default
    <div className="container text-white">
      <h1 className="text-2xl font-bold mb-4">NAMASTE Compass: ICD-11 Mapper</h1>
      <form onSubmit={handleMapTerm} className="flex items-center space-x-2 mb-4">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Enter an Ayush term (e.g., Vataja Hridroga)"
          disabled={isLoading}
          // Added styling for the input box
          className="flex-grow p-2 rounded-md bg-gray-800 border border-gray-600 text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
        />
        <button
          type="submit"
          disabled={isLoading}
          // Added styling for the button
          className="px-4 py-2 rounded-md bg-blue-600 hover:bg-blue-700 text-white font-semibold disabled:bg-gray-500"
        >
          {isLoading ? 'Mapping...' : 'Map to ICD-11'}
        </button>
      </form>

      {/* Added styling for the error message */}
      {error && <div className="p-4 rounded-md bg-red-900 border border-red-700 text-red-300">Error: {error}</div>}

      {results.length > 0 && (
        <div className="results-container mt-6">
          <h2 className="text-xl font-semibold mb-2">Top {results.length} Matches for "{query}"</h2>
          <ul className="space-y-4">
            {results.map((match) => (
              // Added styling for each list item
              <li key={match.icd_id} className="p-4 rounded-md bg-gray-800 border border-gray-700">
                <strong className="text-lg text-blue-400">{match.icd_id}: {match.title}</strong>
                <p className="text-sm text-gray-400 mt-1">Score: {match.final_score.toFixed(4)}</p>
                <p className="mt-2 text-gray-300">{match.definition}</p>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
  // --- End of Changed Section ---
};