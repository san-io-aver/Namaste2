import React, { useState, useEffect, useMemo } from "react";
import { Download, Edit, Trash2, CheckCircle2, Clock, Zap, Search, PlusCircle } from "lucide-react";
import { Header } from "@/components/Layout/Header";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ConceptMapVisualizer } from "@/components/Search/ConceptMapVisualizer";
import { useAuth } from "@/context/AuthContext";

// --- Types ---
interface Mapping {
  id: string;
  sourceCode: string;
  sourceTerm: string;
  targetCode: string;
  targetTerm: string;
  confidence: number;
  status: "approved" | "pending" | "auto-suggested";
  reviewer: string | null;
  tradition: string;
  mappedDate: string;
  notes: string;
  source_concept: any;
}

interface IcdMatch {
  icd_id: string;
  title_norm: string;
  definition: string;
  final_score: number;
}

// --- Debounce & Config ---
function debounce<F extends (...args: any[]) => void>(func: F, wait: number) {
  let timeout: ReturnType<typeof setTimeout>;
  return (...args: Parameters<F>) => {
    clearTimeout(timeout);
    timeout = setTimeout(() => func(...args), wait);
  };
}

const API_BASE_URL = "http://127.0.0.1:8000";
const statusConfig = {
  approved: { label: "Approved", icon: CheckCircle2, className: "status-approved" },
  pending: { label: "Pending Validation", icon: Clock, className: "status-pending" },
  "auto-suggested": { label: "Auto-suggested", icon: Zap, className: "status-auto" },
};

// --- Component ---
export default function ConceptMaps() {
  const { currentUser } = useAuth();
  const [mappings, setMappings] = useState<Mapping[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [aiSearchTerm, setAiSearchTerm] = useState("");
  const [isSearching, setIsSearching] = useState(false);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [newMatches, setNewMatches] = useState<IcdMatch[]>([]);
  const [sourceConcept, setSourceConcept] = useState<any>(null);

  const [filterTerm, setFilterTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [traditionFilter, setTraditionFilter] = useState("all");
  
  const [expandedRowId, setExpandedRowId] = useState<string | null>(null);
  const [editingRowId, setEditingRowId] = useState<string | null>(null);
  const [editFormData, setEditFormData] = useState<Partial<Mapping> | null>(null);

  useEffect(() => {
    const fetchMappings = async () => {
      try {
        setIsLoading(true);
        setError(null);
        const response = await fetch(`${API_BASE_URL}/api/mappings`);
        if (!response.ok) throw new Error("Failed to fetch existing mappings.");
        const data: Mapping[] = await response.json();
        setMappings(data);
      } catch (err: any) {
        setError(err.message);
      } finally {
        setIsLoading(false);
      }
    };
    fetchMappings();
  }, []);

  const fetchSuggestions = async (query: string) => {
    if (!query.trim()) { setSuggestions([]); return; }
    try {
      const response = await fetch(`${API_BASE_URL}/api/autocomplete?query=${encodeURIComponent(query)}`);
      if (!response.ok) return;
      const data = await response.json();
      setSuggestions(data.suggestions || []);
    } catch (err) { console.error("Autocomplete failed:", err); }
  };

  const debouncedFetch = useMemo(() => debounce(fetchSuggestions, 300), []);

  const handleSearch = async (term?: string) => {
    const query = term || aiSearchTerm;
    if (!query.trim()) return;
    setIsSearching(true);
    setNewMatches([]);
    setSourceConcept(null);
    setSuggestions([]);
    setError(null);
    try {
      const response = await fetch(`${API_BASE_URL}/api/map-term`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query }),
      });
      if (!response.ok) throw new Error("Mapping search failed.");
      const data = await response.json();
      if (data.error) throw new Error(data.error);
      setNewMatches(data.matches || []);
      setSourceConcept(data.source_concept || { ayush_term: query });
    } catch (err: any) {
      setError(err.message);
    } finally {
      setIsSearching(false);
    }
  };

  const handleAddMapping = async (match: IcdMatch) => {
    const newMappingPayload = {
      sourceCode: sourceConcept?.ayush_code || "N/A",
      sourceTerm: sourceConcept?.ayush_term,
      targetCode: match.icd_id,
      targetTerm: match.title_norm,
      confidence: Math.round(match.final_score * 100),
      status: "pending" as const,
      reviewer: null,
      tradition: sourceConcept?.tradition || "Ayurveda",
      notes: "Added from AI suggestion.",
      source_concept: sourceConcept,
    };
    try {
      const response = await fetch(`${API_BASE_URL}/api/add-mapping`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(newMappingPayload),
      });
      if (!response.ok) throw new Error("Failed to save mapping.");
      const savedMapping = await response.json();
      if (savedMapping.status === 'success' && savedMapping.data) {
        setMappings(prev => [savedMapping.data, ...prev]);
        setNewMatches([]);
        setSourceConcept(null);
        setAiSearchTerm("");
        setStatusFilter("all");
        setTraditionFilter("all");
        setFilterTerm("");
      } else {
         throw new Error(savedMapping.message || "Failed to save mapping.");
      }
    } catch (err: any) {
      setError(err.message);
    }
  };
  
  const handleApprove = async (id: string) => {
    const updatePayload = {
      status: "approved" as const,
      reviewer: currentUser?.name || "Unknown Reviewer",
    };
    try {
      const response = await fetch(`${API_BASE_URL}/api/update-mapping/${id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(updatePayload),
      });
      if (!response.ok) throw new Error("Failed to update status on the server.");
      
      const result = await response.json();
      if (result.status !== 'success') throw new Error(result.message);

      setMappings(prev =>
        prev.map(m => (m.id === id ? result.data : m))
      );
    } catch (err: any) {
      console.error("Failed to approve mapping:", err);
      setError(err.message);
    }
  };

  const handleDelete = async (id: string, sourceTerm: string) => {
    if (!window.confirm(`Are you sure you want to delete the mapping for "${sourceTerm}"?`)) {
      return;
    }
    try {
      const response = await fetch(`${API_BASE_URL}/api/delete-mapping/${id}`, {
        method: "DELETE",
      });
      if (!response.ok) throw new Error("Failed to delete the mapping on the server.");
      setMappings(prev => prev.filter(m => m.id !== id));
    } catch (err: any) {
      console.error("Failed to delete mapping:", err);
      setError(err.message);
    }
  };

  const handleEditStart = (mapping: Mapping) => {
    setEditingRowId(mapping.id);
    setEditFormData(mapping);
  };
  
  const handleEditCancel = () => {
    setEditingRowId(null);
    setEditFormData(null);
  };
  
  const handleEditChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { name, value } = e.target;
    if (editFormData) {
      setEditFormData({ ...editFormData, [name]: value });
    }
  };
  
  const handleEditSave = async () => {
    if (!editingRowId || !editFormData) return;
    try {
      const response = await fetch(`${API_BASE_URL}/api/update-mapping/${editingRowId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(editFormData),
      });
      if (!response.ok) throw new Error("Failed to save changes.");
      const result = await response.json();
      if (result.status !== 'success') throw new Error(result.message);
      setMappings(prev => prev.map(m => (m.id === editingRowId ? result.data : m)));
      handleEditCancel();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const filteredMappings = useMemo(() => {
    return mappings.filter(m => {
        const matchesFilterTerm = filterTerm === "" ||
          m.sourceTerm.toLowerCase().includes(filterTerm.toLowerCase()) ||
          m.targetTerm.toLowerCase().includes(filterTerm.toLowerCase());
        const matchesStatus = statusFilter === "all" || m.status === statusFilter;
        const matchesTradition = traditionFilter === "all" || m.tradition === traditionFilter;
        return matchesFilterTerm && matchesStatus && matchesTradition;
    });
  }, [mappings, filterTerm, statusFilter, traditionFilter]);

  const getConfidenceColor = (confidence: number) => {
    if (confidence >= 80) return "text-green-600 dark:text-green-400";
    if (confidence >= 60) return "text-yellow-600 dark:text-yellow-400";
    return "text-red-600 dark:text-red-400";
  };

  const handleToggleRow = (id: string) => {
    setExpandedRowId(prevId => (prevId === id ? null : id));
  };
  
  return (
    <div className="min-h-screen bg-background">
      <Header />
      <div className="pt-16">
        <div className="container mx-auto px-4 py-8">
          <h1 className="text-3xl font-bold">ConceptMap Manager</h1>
          
          <Card className="card-medical my-6">
            <CardContent className="pt-6">
              <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
                 <div className="relative md:col-span-2">
                   <Search className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
                   <Input placeholder="Find a new mapping (e.g., Agnimandya)..." value={aiSearchTerm} onChange={(e) => { setAiSearchTerm(e.target.value); debouncedFetch(e.target.value); }} onKeyDown={(e) => e.key === "Enter" && handleSearch()} className="pl-10"/>
                    {suggestions.length > 0 && ( <ul className="absolute z-10 bg-background border rounded-md w-full mt-1 max-h-60 overflow-y-auto shadow-lg"> {suggestions.map((s, i) => ( <li key={i} className="px-4 py-2 hover:bg-muted cursor-pointer" onClick={() => { setAiSearchTerm(s); handleSearch(s); }}> {s} </li> ))} </ul> )}
                 </div>
                 <div className="relative">
                   <Search className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
                   <Input placeholder="Filter saved mappings..." value={filterTerm} onChange={(e) => setFilterTerm(e.target.value)} className="pl-10"/>
                 </div>
                 <Select value={traditionFilter} onValueChange={setTraditionFilter}>
                   <SelectTrigger><SelectValue placeholder="Tradition"/></SelectTrigger>
                   <SelectContent>
                     <SelectItem value="all">All Traditions</SelectItem>
                     <SelectItem value="Ayurveda">Ayurveda</SelectItem>
                     <SelectItem value="Siddha">Siddha</SelectItem>
                     <SelectItem value="Unani">Unani</SelectItem>
                   </SelectContent>
                 </Select>
                 <Select value={statusFilter} onValueChange={setStatusFilter}>
                    <SelectTrigger><SelectValue placeholder="Status"/></SelectTrigger>
                   <SelectContent>
                     <SelectItem value="all">All Statuses</SelectItem>
                     <SelectItem value="approved">Approved</SelectItem>
                     <SelectItem value="pending">Pending</SelectItem>
                     <SelectItem value="auto-suggested">Auto-suggested</SelectItem>
                   </SelectContent>
                 </Select>
               </div>
            </CardContent>
          </Card>

          {(isSearching || newMatches.length > 0 || (error && !isLoading)) && (
            <Card className="card-medical mb-6">
              <CardContent className="pt-6">
                <h3 className="font-semibold mb-2">AI Search Results</h3>
                {isSearching && <p className="text-muted-foreground">Searching...</p>}
                {error && <p className="text-red-500">{error}</p>}
                {!isSearching && newMatches.map(match => (
                  <div key={match.icd_id} className="flex items-center justify-between p-2 rounded-md hover:bg-muted/50">
                    <div>
                      <p className="font-medium">{match.title_norm} ({match.icd_id})</p>
                      <p className="text-sm text-muted-foreground">Confidence: {(match.final_score * 100).toFixed(1)}%</p>
                    </div>
                    <Button size="sm" onClick={() => handleAddMapping(match)}><PlusCircle className="w-4 h-4 mr-2" /> Add to List</Button>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}

          <Card className="card-medical">
            <div className="p-4 border-b flex justify-between items-center">
              <h3 className="font-semibold">Saved Mappings</h3>
              <span className="text-sm text-muted-foreground">{filteredMappings.length} of {mappings.length} showing</span>
            </div>
            {isLoading && <div className="text-center p-8">Loading saved mappings...</div>}
            {!isLoading && !error && (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Source Term (NAMASTE)</TableHead>
                    <TableHead>Target Term (ICD-11)</TableHead>
                    <TableHead>Confidence</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Reviewer</TableHead>
                    <TableHead className="text-right">Actions</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {filteredMappings.length === 0 ? (
                    <TableRow><TableCell colSpan={6} className="h-24 text-center">No mappings match your filters.</TableCell></TableRow>
                  ) : (
                    filteredMappings.map((mapping) => {
                      const StatusIcon = statusConfig[mapping.status]?.icon;
                      const isEditing = editingRowId === mapping.id;
                      
                      if (isEditing && editFormData) {
                        return (
                          <TableRow key={`${mapping.id}-edit`} className="bg-muted/50">
                            <TableCell><Input name="sourceTerm" value={editFormData.sourceTerm} onChange={handleEditChange} /></TableCell>
                            <TableCell><Input name="targetTerm" value={editFormData.targetTerm} onChange={handleEditChange} /></TableCell>
                            <TableCell><Input name="confidence" type="number" value={editFormData.confidence} onChange={handleEditChange} className="w-20" /></TableCell>
                            <TableCell>
                              <Select value={editFormData.status} onValueChange={(value) => setEditFormData({...editFormData, status: value as Mapping['status']})}>
                                <SelectTrigger><SelectValue/></SelectTrigger>
                                <SelectContent>
                                  <SelectItem value="approved">Approved</SelectItem>
                                  <SelectItem value="pending">Pending</SelectItem>
                                  <SelectItem value="auto-suggested">Auto-suggested</SelectItem>
                                </SelectContent>
                              </Select>
                            </TableCell>
                            <TableCell><Input name="reviewer" value={editFormData.reviewer || ""} onChange={handleEditChange} /></TableCell>
                            <TableCell className="text-right">
                              <div className="flex gap-2 justify-end">
                                <Button size="sm" onClick={handleEditSave}>Save</Button>
                                <Button size="sm" variant="outline" onClick={handleEditCancel}>Cancel</Button>
                              </div>
                            </TableCell>
                          </TableRow>
                        );
                      }
                      
                      return (
                        <React.Fragment key={mapping.id}>
                          <TableRow onClick={() => handleToggleRow(mapping.id)} className="cursor-pointer hover:bg-muted/50">
                            <TableCell>
                              <div>
                                <div className="font-medium text-foreground">{mapping.sourceTerm}</div>
                                <div className="text-sm text-muted-foreground">{mapping.sourceCode}</div>
                                <Badge variant="outline" className="mt-1 text-xs">{mapping.tradition}</Badge>
                              </div>
                            </TableCell>
                            <TableCell>
                              <div>
                                <div className="font-medium text-foreground">{mapping.targetTerm}</div>
                                <div className="text-sm text-muted-foreground">{mapping.targetCode}</div>
                              </div>
                            </TableCell>
                            <TableCell>
                              <div className={`font-bold ${getConfidenceColor(mapping.confidence)}`}>
                                {mapping.confidence}%
                              </div>
                            </TableCell>
                            <TableCell>
                              <Badge className={`${statusConfig[mapping.status]?.className} w-fit`}>
                                {StatusIcon && <StatusIcon className="w-3 h-3 mr-1" />}
                                {statusConfig[mapping.status]?.label}
                              </Badge>
                            </TableCell>
                            <TableCell>
                              {mapping.reviewer || <span className="text-muted-foreground">Pending</span>}
                            </TableCell>
                            <TableCell className="text-right" onClick={(e) => e.stopPropagation()}>
                              <div className="flex gap-1 justify-end">
                                {mapping.status !== "approved" && <Button size="sm" variant="outline" onClick={() => handleApprove(mapping.id)} className="text-green-600 border-green-600 hover:bg-green-50"><CheckCircle2 className="w-3 h-3 mr-1" /> Approve</Button>}
                                <Button size="icon" variant="ghost" onClick={() => handleEditStart(mapping)}><Edit className="w-4 h-4" /></Button>
                                <Button size="icon" variant="ghost" className="text-destructive" onClick={() => handleDelete(mapping.id, mapping.sourceTerm)}><Trash2 className="w-4 h-4" /></Button>
                              </div>
                            </TableCell>
                          </TableRow>
                          {expandedRowId === mapping.id && (
                             <TableRow className="bg-muted/20 hover:bg-muted/20"><TableCell colSpan={6} className="p-0"><ConceptMapVisualizer source={mapping.source_concept} target={{ ...mapping, title_norm: mapping.targetTerm, final_score: mapping.confidence / 100 }} /></TableCell></TableRow>
                          )}
                        </React.Fragment>
                      );
                    })
                  )}
                </TableBody>
              </Table>
            )}
            {error && <div className="text-center p-8 text-red-500">Error: {error}</div>}
          </Card>
        </div>
      </div>
    </div>
  );
}