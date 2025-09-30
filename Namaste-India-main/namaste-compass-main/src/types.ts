export interface IcdMatch {
  icd_id: string;
  title: string;
  definition: string;
  sim: number;
  final_score: number;
}

export interface ApiResponse {
  query: string;
  matches: IcdMatch[];
  error?: string;
}