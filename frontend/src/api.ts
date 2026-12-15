import type {
  AppInfo,
  ArxivItem,
  BookItem,
  ContentSource,
  DocumentReaderResponse,
  DocumentSummary,
  LearningStats,
  LLMProfileInfo,
  ParagraphAnalysisAI,
  RssItem,
  TocItem,
  UserProfile,
  VocabItem,
  WordContextAI,
  WordDetail,
} from './types';

export const API_ORIGIN = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '');
const BASE = `${API_ORIGIN}/api/v1`;

function getTrialClientId(): string {
  const key = 'zhishu_trial_cid';
  let cid = localStorage.getItem(key);
  if (!cid) {
    cid = (crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(36).slice(2)}`);
    localStorage.setItem(key, cid);
  }
  return cid;
}

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const headers = new Headers(options?.headers || {});
  headers.set('X-Trial-Client-Id', getTrialClientId());
  const res = await fetch(`${BASE}${url}`, { ...options, headers });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'Request failed');
  }
  return res.json();
}

export const api = {
  getAppInfo: () => request<AppInfo>('/app/info'),

  getProfile: () => request<UserProfile>('/profile'),

  updateProfile: (payload: Partial<UserProfile>) =>
    request<UserProfile>('/profile', {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  listDocuments: () => request<DocumentSummary[]>('/documents'),

  importText: (title: string, text: string, domain = 'general') =>
    request<DocumentSummary>('/documents/import-text', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title, text, domain }),
    }),

  importUrl: (url: string, domain = 'general') =>
    request<DocumentSummary>('/documents/import-url', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url, domain }),
    }),

  importFile: (file: File, domain = 'general') => {
    const form = new FormData();
    form.append('file', file);
    form.append('domain', domain);
    return request<DocumentSummary>('/documents/import-file', {
      method: 'POST',
      body: form,
    });
  },

  getDocumentReader: (docId: number, offset = 0, limit = 20) =>
    request<DocumentReaderResponse>(`/documents/${docId}?offset=${offset}&limit=${limit}`),

  getDocumentToc: (docId: number) => request<TocItem[]>(`/documents/${docId}/toc`),

  updateProgress: (docId: number, last_paragraph_index: number) =>
    request<{ ok: boolean }>(`/documents/${docId}/progress`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ last_paragraph_index }),
    }),

  deleteDocument: (docId: number) =>
    request<{ ok: boolean }>(`/documents/${docId}`, { method: 'DELETE' }),

  lookupWord: (word: string) => request<WordDetail>(`/vocabulary/lookup/${encodeURIComponent(word)}`),

  updateWordMastery: (
    word: string,
    mastery: number,
    extra?: { custom_meaning?: string; note?: string; example_sentence?: string }
  ) =>
    request(`/vocabulary/${encodeURIComponent(word)}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mastery, ...extra }),
    }),

  // AI endpoints
  listModels: () => request<LLMProfileInfo[]>('/ai/models'),

  batchGloss: (words: { lemma: string; context: string }[]) =>
    request<{ updated: Record<string, { zh_short: string }>; error?: string }>('/ai/batch-gloss', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ words }),
    }),

  prefetchParagraphSemantics: (paragraphs: { paragraph_id: number; text: string }[], domain = 'general') =>
    request<{ processed: number; error?: string }>('/ai/paragraph-semantic', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ paragraphs, domain }),
    }),

  submitPredictionFeedback: (payload: {
    event_type:
      | 'false_positive'
      | 'false_negative'
      | 'escalate_sentence'
      | 'pulse_too_many'
      | 'pulse_just_right'
      | 'pulse_too_hard';
    lemma?: string;
    document_id?: number;
    paragraph_id?: number;
    zipf?: number;
  }) =>
    request<{ ok: boolean }>('/ai/feedback', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  wordContextAI: (word: string, sentence: string) =>
    request<WordContextAI>('/ai/word-context', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ word, sentence }),
    }),

  paragraphTranslate: (paragraph_id: number, text: string, domain = 'general') =>
    request<{ translation: string; _cached?: boolean; _model?: string }>('/ai/paragraph', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ paragraph_id, text, mode: 'translate', domain }),
    }),

  paragraphAnalyze: (paragraph_id: number, text: string, domain = 'general') =>
    request<ParagraphAnalysisAI>('/ai/paragraph', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ paragraph_id, text, mode: 'analyze', domain }),
    }),

  selectionAI: (selection: string, context: string, mode: 'translate' | 'phrase') =>
    request<{
      translation?: string;
      phrase?: string;
      meaning?: string;
      explanation?: string;
      _model?: string;
    }>('/ai/selection', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ selection, context, mode }),
    }),

  // Settings & LLM Config
  getLLMSettings: () => request<LLMProfileInfo[]>('/settings/llm'),

  saveLLMSetting: (payload: {
    key: string;
    label: string;
    provider_type?: 'openai_compat' | 'local_gguf';
    base_url?: string;
    model?: string;
    model_path?: string;
    api_key?: string;
  }) =>
    request<LLMProfileInfo[]>('/settings/llm', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  scanModelPath: (path: string) =>
    request<{ exists: boolean; files: string[]; message: string }>('/settings/llm/scan-path', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path }),
    }),

  testLLMSetting: (key: string) =>
    request<{ ok: boolean; model?: string; reply?: string; message?: string }>('/settings/llm/test', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ key }),
    }),

  // Vocab, Dictionary, Stats & Review
  listVocabulary: (mastery?: number, q?: string) => {
    const params = new URLSearchParams();
    if (mastery !== undefined) params.set('mastery', String(mastery));
    if (q) params.set('q', q);
    const qs = params.toString();
    return request<VocabItem[]>(`/vocabulary${qs ? `?${qs}` : ''}`);
  },

  getStats: () => request<LearningStats>('/vocabulary/stats'),

  getReviewQueue: (limit = 15) => request<VocabItem[]>(`/vocabulary/review?limit=${limit}`),

  addDictEntry: (payload: {
    word: string;
    zh_short: string;
    zh_detail?: string;
    phonetic?: string;
    cefr?: string;
    add_to_learning?: boolean;
  }) =>
    request<{ ok: boolean; lemma: string }>('/vocabulary/dictionary/entry', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  importDictFile: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return request<{ ok: boolean; imported_count: number }>('/vocabulary/dictionary/import', {
      method: 'POST',
      body: form,
    });
  },

  // Sources Hub endpoints
  listSources: () => request<ContentSource[]>('/sources'),

  createSource: (payload: Omit<ContentSource, 'id'>) =>
    request<ContentSource>('/sources', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  deleteSource: (id: number) => request<{ ok: boolean }>(`/sources/${id}`, { method: 'DELETE' }),

  searchArxiv: (query: string) =>
    request<ArxivItem[]>(`/sources/arxiv?query=${encodeURIComponent(query)}`),

  searchBooks: (query: string) =>
    request<BookItem[]>(`/sources/books?query=${encodeURIComponent(query)}`),

  fetchRss: (sourceId: number) => request<RssItem[]>(`/sources/${sourceId}/rss`),

  importRemote: (payload: {
    title: string;
    url: string;
    format: 'url' | 'pdf' | 'epub' | 'txt';
    domain: string;
  }) =>
    request<DocumentSummary>('/sources/import-remote', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
};
