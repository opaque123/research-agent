export type Project = {
  id: number;
  name: string;
  description: string;
  created_at: string;
};

export type DocumentItem = {
  id: number;
  project_id: number;
  filename: string;
  mime_type: string;
  status: 'parsing' | 'ready' | 'analyzing' | 'complete' | 'failed' | string;
  status_message: string;
  created_at: string;
  updated_at: string;
};

export type Evidence = {
  locator_type: 'page' | 'paragraph' | 'file';
  locator_value: string;
  quote: string;
};

export type Finding = {
  id: number;
  text: string;
  evidences: Evidence[];
};

export type ResearchCard = {
  id: number;
  project_id: number;
  document_id: number;
  title: string;
  document_type: string;
  research_question: string;
  methods: string;
  data_materials: string;
  key_findings: Finding[];
  limitations: string;
  quotable_points: string[];
  keywords: string[];
  personal_notes: string;
  created_at: string;
  updated_at: string;
  document: DocumentItem | null;
};
