export type CardPatch = {
  title?: string;
  research_question?: string;
  methods?: string;
  data_materials?: string;
  key_findings?: {
    text: string;
    evidences: {
      locator_type: 'page' | 'paragraph' | 'file';
      locator_value: string;
      quote: string;
    }[];
  }[];
  limitations?: string;
  quotable_points?: string[];
  keywords?: string[];
  personal_notes?: string;
};
