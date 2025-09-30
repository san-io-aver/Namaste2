// src/components/Search/SearchInterface.tsx

import { useState } from "react";
import { Search, ChevronDown, ChevronUp } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card } from "@/components/ui/card";
import { ConceptMapVisualizer } from "./ConceptMapVisualizer"; // Import the new component

// --- TYPES SECTION ---
interface IcdMatch {
  icd_id: string;
  title_norm: string;
  definition: string;
  final_score: number;
}

interface ApiResponse {
  query: string;
  matches: IcdMatch[];
  source_concept?: any;
  error?: string;
}

// --- DEBOUNCE HELPER ---
function debounce<F extends (...args: any[]) => void>(func: F, wait: number) {
  let timeout: ReturnType<typeof setTimeout>;
  return (...args: Parameters<F>) => {
    clearTimeout(timeout);
    timeout = setTimeout(() => func(...args), wait);
  };
}

// --- COMPONENT START ---
export function SearchInterface() {
  const [searchTerm, setSearchTerm] = useState("");
  const [icdMatches, setIcdMatches] = useState<IcdMatch[]>([]);
  const [hasSearched, setHasSearched] = useState(false);
  const [isSearching, setIsSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [suggestions, setSuggestions] = useState<IcdMatch[]>([]);
  const [sourceConcept, setSourceConcept] = useState<any>(null);

  // NEW: State to track the expanded result
  const [expandedResultId, setExpandedResultId] = useState<string | null>(null);

  const API_BASE_URL = "http://127.0.0.1:8000";

  // --- FETCH SUGGESTIONS (no changes) ---
  const fetchSuggestions = async (query: string) => {
    if (!query.trim()) { setSuggestions([]); return; }
    try {
      const response = await fetch(`${API_BASE_URL}/api/autocomplete?query=${encodeURIComponent(query)}`);
      if (!response.ok) throw new Error(`HTTP error! Status: ${response.status}`);
      const data: { query: string; suggestions: string[] } = await response.json();
      const mappedSuggestions = data.suggestions.map((term, index) => ({ icd_id: `suggestion-${index}`, title_norm: term, definition: "", final_score: 0 }));
      setSuggestions(mappedSuggestions);
    } catch (err: any) { console.error("Failed to fetch suggestions:", err); }
  };

  const debouncedFetch = debounce(fetchSuggestions, 250);

  // --- MAIN SEARCH FUNCTION (updated) ---
  const handleSearch = async (term?: string) => {
    const query = term || searchTerm;
    if (!query.trim()) return;

    setIsSearching(true);
    setHasSearched(true);
    setIcdMatches([]);
    setError(null);
    setSuggestions([]);
    setSourceConcept(null);
    setExpandedResultId(null); // Reset expanded view on new search

    try {
      const response = await fetch(`${API_BASE_URL}/api/map-term`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query }),
      });
      if (!response.ok) throw new Error(`HTTP error! Status: ${response.status}`);

      const data: ApiResponse = await response.json();
      if (data.error) setError(data.error);
      else {
        setIcdMatches(data.matches);
        setSourceConcept(data.source_concept || null);
      }
    } catch (err: any) {
      console.error("Failed to fetch mapping:", err);
      setError(err.message || "An unexpected error occurred.");
    } finally {
      setIsSearching(false);
    }
  };
  
  const getConfidenceColor = (score: number) => {
    const percentage = score * 100;
    if (percentage >= 80) return "bg-green-500";
    if (percentage >= 60) return "bg-yellow-500";
    return "bg-red-500";
  };
  
  // --- Toggle function for expanding/collapsing results ---
  const handleToggleExpand = (icdId: string) => {
    setExpandedResultId(prevId => (prevId === icdId ? null : icdId));
  };

  return (
    <div className="min-h-screen pt-16 bg-background">
      <div className="container mx-auto px-4 py-8">
        {/* Search Section (no changes) */}
        <div className="max-w-4xl mx-auto mb-8">
          <div className="text-center mb-6">
             <h2 className="text-3xl font-bold text-foreground mb-2">Map NAMASTE Terms to ICD-11</h2>
             <p className="text-muted-foreground">Search for traditional medicine terms and find their international classifications</p>
          </div>
          <div className="flex gap-2 max-w-2xl mx-auto relative">
             <div className="flex-1 relative">
                <Search className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
                <Input placeholder="Enter NAMASTE term (e.g., Agnimandya)" value={searchTerm} onChange={(e) => { setSearchTerm(e.target.value); debouncedFetch(e.target.value); }} onKeyDown={(e) => e.key === "Enter" && handleSearch()} className="pl-10 h-12 text-lg" />
                {suggestions.length > 0 && (
                <ul className="absolute z-50 bg-background border border-muted rounded-md w-full mt-1 max-h-60 overflow-y-auto shadow-lg">
                   {suggestions.map((item) => (
                   <li key={item.icd_id} className="px-4 py-2 hover:bg-muted cursor-pointer" onClick={() => { setSearchTerm(item.title_norm); handleSearch(item.title_norm); }}>
                      {item.title_norm}
                   </li>
                   ))}
                </ul>
                )}
             </div>
             <Button onClick={() => handleSearch()} disabled={isSearching || !searchTerm.trim()} className="btn-medical h-12 px-6">
                {isSearching ? "Searching..." : "Search"}
             </Button>
          </div>
        </div>

        {/* Error Display (no changes) */}
        {error && (<div className="max-w-4xl mx-auto p-4 rounded-md bg-red-900 border border-red-700 text-red-300"><strong>Error:</strong> {error}</div>)}

        {/* Results Section (UPDATED) */}
        {hasSearched && !isSearching && !error && (
          <div className="max-w-4xl mx-auto">
            {icdMatches.length > 0 ? (
              <div className="space-y-2">
                <h3 className="text-xl font-semibold mb-4 text-foreground">
                  Top {icdMatches.length} ICD-11 Matches for "{sourceConcept?.ayush_term || searchTerm}"
                </h3>
                {icdMatches.map((match) => (
                  <Card key={match.icd_id} className="card-medical overflow-hidden">
                    {/* Clickable Header */}
                    <div className="p-4 flex justify-between items-center cursor-pointer hover:bg-muted/50" onClick={() => handleToggleExpand(match.icd_id)}>
                      <div className="flex-1 pr-4">
                        <p className="font-semibold text-lg text-primary">{match.title_norm}</p>
                        <div className="flex items-center justify-between mt-2">
                          <span className="text-sm font-medium text-foreground">Confidence Score</span>
                          <span className="text-sm font-bold text-foreground">{(match.final_score * 100).toFixed(2)}%</span>
                        </div>
                        <div className="w-full bg-muted rounded-full h-2.5 mt-1">
                          <div className={`${getConfidenceColor(match.final_score)} h-2.5 rounded-full`} style={{ width: `${match.final_score * 100}%` }}/>
                        </div>
                      </div>
                      {expandedResultId === match.icd_id ? <ChevronUp className="w-5 h-5 text-muted-foreground" /> : <ChevronDown className="w-5 h-5 text-muted-foreground" />}
                    </div>

                    {/* Expanded Content */}
                    {expandedResultId === match.icd_id && sourceConcept && (
                      <ConceptMapVisualizer source={sourceConcept} target={match} />
                    )}
                  </Card>
                ))}
              </div>
            ) : (
              <div className="text-center py-16"><h3 className="text-lg font-medium text-foreground">No matches found.</h3><p className="text-muted-foreground">Please try a different search term.</p></div>
            )}
          </div>
        )}

        {/* Empty State (no changes) */}
        {!hasSearched && !isSearching && (<div className="text-center py-16"><div className="w-24 h-24 bg-muted rounded-full flex items-center justify-center mx-auto mb-4"><Search className="w-10 h-10 text-muted-foreground" /></div><h3 className="text-lg font-medium text-foreground mb-2">Start by searching for a NAMASTE term</h3></div>)}
      </div>
    </div>
  );
}