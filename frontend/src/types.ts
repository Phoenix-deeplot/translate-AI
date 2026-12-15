export interface UserProfile {
  user_id: string;
  cefr_level: 'A1' | 'A2' | 'B1' | 'B2' | 'C1' | 'C2';
  vocab_size: number;
  annotation_density: number;
  reading_mode: 'original' | 'adaptive' | 'intensive';
  active_llm_profile: string;
  auto_syntax?: boolean | number;
}

export interface LLMProfileInfo {
  key: string;
  label: string;
  model: string;
  provider_type?: 'openai_compat' | 'local_gguf';
  model_path?: string;
  is_local: boolean;
  configured: boolean;
  active: boolean;
  base_url?: string;
  has_api_key?: boolean;
  masked_key?: string;
}

export interface VocabItem {
  lemma: string;
  mastery: number;
  lookup_count: number;
  custom_meaning: string;
  note: string;
  example_sentence: string;
  updated_at: string;
  phonetic?: string;
  zh_short?: string;
  zh_detail?: string;
  cefr?: string;
}

export interface LearningStats {
  documents_count: number;
  library_total_words: number;
  vocabulary_total: number;
  mastery_breakdown: Record<number, number>;
  dictionary_entries_count: number;
  ai_cache_count: number;
  total_lookups: number;
}

export interface DocumentSummary {
  id: number;
  title: string;
  source_type: string;
  source_ref: string;
  domain: string;
  total_words: number;
  last_paragraph_index: number;
  paragraph_count?: number;
  created_at: string;
}

export interface TocItem {
  chapter_title: string;
  start_index: number;
  paragraph_count: number;
}

export interface WordAnnotation {
  start: number;
  end: number;
  surface: string;
  lemma: string;
  zipf: number;
  cefr: string;
  phonetic: string;
  mastery: number | null;
  display: 'ruby' | 'highlight' | 'underline' | 'none';
  tier?: 'hard' | 'medium' | 'learning' | 'phrase' | 'normal';
  zh_short: string;
}

export interface SentenceHint {
  start: number;
  end: number;
  text: string;
  complexity: number;
  chunks: string[];
  backbone: string;
  downgraded_count?: number;
}

export interface ParagraphItem {
  id: number;
  paragraph_index: number;
  chapter_title: string;
  text: string;
  word_count: number;
  annotations: WordAnnotation[];
  sentence_hints?: SentenceHint[];
}

export interface DocumentReaderResponse {
  document: DocumentSummary;
  total_paragraphs: number;
  offset: number;
  limit: number;
  paragraphs: ParagraphItem[];
}

export interface WordDetail {
  surface: string;
  lemma: string;
  zipf: number;
  phonetic: string;
  pos: string;
  zh_short: string;
  zh_detail: string;
  cefr: string;
  mastery: number;
  lookup_count: number;
  custom_meaning: string;
  note: string;
}

export interface WordContextAI {
  lemma: string;
  pos: string;
  contextual_meaning: string;
  explanation: string;
  is_domain_term: boolean;
  _cached?: boolean;
  _model?: string;
}

export interface ParagraphAnalysisAI {
  core_point: string;
  hard_sentence: string;
  syntax_breakdown: string;
  domain_concepts: { term: string; explanation: string }[];
  _cached?: boolean;
  _model?: string;
}

export interface ContentSource {
  id: number;
  name: string;
  category: string;
  source_type: 'rss' | 'arxiv' | 'gutendex';
  url_or_query: string;
}

export interface ArxivItem {
  title: string;
  summary: string;
  published: string;
  authors: string;
  pdf_url: string;
  abs_url: string;
}

export interface BookItem {
  id: number;
  title: string;
  authors: string;
  subjects: string[];
  epub_url: string;
  txt_url: string;
  download_count: number;
}

export interface RssItem {
  title: string;
  link: string;
  summary: string;
  published: string;
}

export type ReaderTheme = 'paper' | 'light' | 'dark';

export interface AppInfo {
  app_mode: 'desktop' | 'web_trial';
  desktop_download_url: string;
  desktop_mac_url?: string;
  cn_mirror_url?: string;
  trial_remaining: number;
  trial_limit: number;
  trial_window_hours: number;
}
