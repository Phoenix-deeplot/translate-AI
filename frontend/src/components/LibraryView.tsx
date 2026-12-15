import React, { useRef, useState } from 'react';
import {
  BookMarked,
  BookOpen,
  Compass,
  Download,
  FileText,
  Globe,
  Library,
  Plus,
  Search,
  Settings,
  Sparkles,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import { api } from '../api';
import type { AppInfo, DocumentSummary, UserProfile } from '../types';
import { DownloadModal } from './DownloadModal';
import { SettingsModal } from './SettingsModal';
import { SourcesHub } from './SourcesHub';
import { VocabAndStatsView } from './VocabAndStatsView';

interface LibraryViewProps {
  documents: DocumentSummary[];
  profile: UserProfile;
  appInfo?: AppInfo | null;
  onProfileChange: (next: UserProfile) => void;
  onOpenDocument: (docId: number) => void;
  onRefresh: () => void;
}

export const LibraryView: React.FC<LibraryViewProps> = ({
  documents,
  profile,
  appInfo,
  onProfileChange,
  onOpenDocument,
  onRefresh,
}) => {
  const [pageTab, setPageTab] = useState<'library' | 'discover' | 'vocab'>('library');
  const [showSettings, setShowSettings] = useState(false);
  const [showDownloadModal, setShowDownloadModal] = useState(false);
  const [showImportModal, setShowImportModal] = useState(false);

  // Top global word search state
  const [searchText, setSearchText] = useState('');
  const [searchResult, setSearchResult] = useState<{
    lemma: string;
    phonetic: string;
    zh_short: string;
    zh_detail: string;
    cefr: string;
    zipf: number;
    aiMeaning?: string;
    aiExplanation?: string;
  } | null>(null);
  const [searchAiLoading, setSearchAiLoading] = useState(false);

  // Import modal state
  const [importTab, setImportTab] = useState<'file' | 'url' | 'text'>('file');
  const [domain, setDomain] = useState('economics');
  const [urlInput, setUrlInput] = useState('');
  const [textTitle, setTextTitle] = useState('');
  const [textBody, setTextBody] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const fileRef = useRef<HTMLInputElement>(null);

  const handleGlobalSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchText.trim()) return;
    const res = await api.lookupWord(searchText.trim());
    setSearchResult({
      lemma: res.lemma,
      phonetic: res.phonetic,
      zh_short: res.zh_short,
      zh_detail: res.zh_detail,
      cefr: res.cefr,
      zipf: res.zipf,
    });
  };

  const handleSearchAI = async () => {
    if (!searchResult) return;
    setSearchAiLoading(true);
    try {
      const res = await api.selectionAI(
        searchResult.lemma,
        `Explain the English word or phrase "${searchResult.lemma}" with common collocations and an example sentence.`,
        'phrase'
      );
      setSearchResult((prev) =>
        prev ? { ...prev, aiMeaning: res.meaning, aiExplanation: res.explanation } : null
      );
    } finally {
      setSearchAiLoading(false);
    }
  };

  const handleFileChange = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    setError('');
    setLoading(true);
    try {
      const doc = await api.importFile(files[0], domain);
      setShowImportModal(false);
      onRefresh();
      onOpenDocument(doc.id);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '导入失败');
    } finally {
      setLoading(false);
    }
  };

  const handleUrlImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!urlInput.trim()) return;
    setError('');
    setLoading(true);
    try {
      const doc = await api.importUrl(urlInput.trim(), domain);
      setUrlInput('');
      setShowImportModal(false);
      onRefresh();
      onOpenDocument(doc.id);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '网页提取失败');
    } finally {
      setLoading(false);
    }
  };

  const handleTextImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!textBody.trim()) return;
    setError('');
    setLoading(true);
    try {
      const doc = await api.importText(textTitle.trim() || '未命名文章', textBody, domain);
      setTextTitle('');
      setTextBody('');
      setShowImportModal(false);
      onRefresh();
      onOpenDocument(doc.id);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '导入失败');
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (e: React.MouseEvent, docId: number) => {
    e.stopPropagation();
    await api.deleteDocument(docId);
    onRefresh();
  };

  const MODE_LABEL: Record<UserProfile['reading_mode'], string> = {
    original: '纯净',
    adaptive: '伴读',
    intensive: '精读',
  };

  return (
    <div className="min-h-screen bg-[#f8f7f4] text-slate-800 pb-20 md:pb-10">
      {/* Top Header: Brand + Global Word Search + Settings */}
      <header className="border-b border-slate-200/80 bg-white/90 backdrop-blur sticky top-0 z-20">
        <div className="max-w-5xl mx-auto px-3 sm:px-6 h-14 flex items-center justify-between gap-2.5 sm:gap-4">
          {/* Brand */}
          <div className="flex items-center gap-2 shrink-0">
            <div className="w-8 h-8 rounded-xl bg-amber-600 text-white flex items-center justify-center shadow-xs">
              <BookOpen className="w-4 h-4" />
            </div>
            <span className="font-bold tracking-tight text-slate-900 text-sm sm:text-base">
              知树翻译
            </span>
          </div>

          {/* Desktop Center Nav (hidden on mobile, mobile uses bottom 3 tabs) */}
          <nav className="hidden md:flex bg-slate-100 p-0.5 rounded-xl text-xs shrink-0">
            {[
              { id: 'library', label: '我的书库', icon: Library },
              { id: 'discover', label: '发现', icon: Compass },
              { id: 'vocab', label: '复习', icon: BookMarked },
            ].map((t) => {
              const Icon = t.icon;
              return (
                <button
                  key={t.id}
                  onClick={() => setPageTab(t.id as typeof pageTab)}
                  className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition ${
                    pageTab === t.id
                      ? 'bg-white shadow-xs font-semibold text-slate-900'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" /> {t.label}
                </button>
              );
            })}
          </nav>

          {/* Global Word Search */}
          <form onSubmit={handleGlobalSearch} className="relative flex-1 max-w-xs sm:max-w-sm">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
              placeholder="查单词 / 短语..."
              className="w-full pl-8 pr-8 py-1.5 text-xs sm:text-sm bg-slate-100/80 border border-transparent focus:border-amber-400 focus:bg-white rounded-full focus:outline-none transition"
            />
            {searchText && (
              <button
                type="button"
                onClick={() => {
                  setSearchText('');
                  setSearchResult(null);
                }}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            )}
          </form>

          {/* Desktop Download CTA (in web_trial) + Settings */}
          <div className="flex items-center gap-2 shrink-0">
            {appInfo?.app_mode === 'web_trial' && (
              <button
                onClick={() => setShowDownloadModal(true)}
                className="hidden sm:flex items-center gap-1 px-3 py-1.5 rounded-xl bg-amber-600 text-white text-xs font-semibold hover:bg-amber-700"
              >
                <Download className="w-3.5 h-3.5" /> 下载桌面版
              </button>
            )}
            <button
              onClick={() => setShowSettings(true)}
              className="p-2 rounded-xl border border-slate-200/80 bg-white hover:bg-slate-50 text-slate-700"
              title="阅读基础设置与 AI 模型配置"
            >
              <Settings className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Instant Global Dictionary Result Dropdown */}
        {searchResult && (
          <div className="border-t border-slate-100 bg-white shadow-lg">
            <div className="max-w-5xl mx-auto px-4 sm:px-6 py-3.5 space-y-2 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-baseline gap-2">
                  <span className="text-base font-bold text-slate-900">{searchResult.lemma}</span>
                  {searchResult.phonetic && (
                    <span className="text-slate-500">{searchResult.phonetic}</span>
                  )}
                  {searchResult.cefr && (
                    <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 font-medium">
                      {searchResult.cefr}
                    </span>
                  )}
                  <span className="text-slate-400">Zipf {searchResult.zipf}</span>
                </div>
                <div className="flex items-center gap-1.5">
                  <button
                    onClick={handleSearchAI}
                    disabled={searchAiLoading}
                    className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-amber-600 text-white hover:bg-amber-700 disabled:opacity-50"
                  >
                    <Sparkles className="w-3 h-3" />
                    {searchAiLoading ? '解析中...' : 'AI 释义'}
                  </button>
                  <button
                    onClick={() => api.updateWordMastery(searchResult.lemma, 2)}
                    className="px-2.5 py-1 rounded-lg border border-slate-200 hover:bg-slate-50"
                  >
                    + 存词库
                  </button>
                  <button
                    onClick={() => setSearchResult(null)}
                    className="p-1 text-slate-400 hover:text-slate-700"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              </div>
              <p className="text-sm font-medium text-slate-800">
                {searchResult.zh_short || '离线词典暂未收录，可点击「AI 释义」'}
              </p>
              {searchResult.zh_detail && (
                <p className="text-slate-600 whitespace-pre-line leading-relaxed max-h-28 overflow-y-auto">
                  {searchResult.zh_detail}
                </p>
              )}
              {searchResult.aiMeaning && (
                <div className="p-2.5 rounded-xl bg-amber-50 border border-amber-200 space-y-1">
                  <div className="font-semibold text-amber-900">AI：{searchResult.aiMeaning}</div>
                  <p className="text-amber-800 leading-relaxed">{searchResult.aiExplanation}</p>
                </div>
              )}
            </div>
          </div>
        )}
      </header>

      {/* Main Page Content */}
      <main className="max-w-5xl mx-auto px-4 sm:px-6 py-5 sm:py-7 space-y-5">
        {pageTab === 'discover' ? (
          <SourcesHub
            onImported={(docId) => {
              onRefresh();
              onOpenDocument(docId);
            }}
          />
        ) : pageTab === 'vocab' ? (
          <VocabAndStatsView />
        ) : (
          <>
            {/* Compact Status + Add Entry Bar */}
            <div className="flex items-center justify-between gap-3 bg-white rounded-2xl border border-slate-200/80 px-4 py-3 shadow-2xs">
              <div
                onClick={() => setShowSettings(true)}
                className="flex flex-wrap items-center gap-1.5 text-xs text-slate-600 cursor-pointer"
              >
                <span className="px-2 py-0.5 rounded-md bg-amber-100 text-amber-800 font-semibold">
                  {profile.cefr_level}
                </span>
                <span>{profile.vocab_size.toLocaleString()} 词</span>
                <span className="text-slate-300">·</span>
                <span>{MODE_LABEL[profile.reading_mode]}模式</span>
                {appInfo?.app_mode === 'web_trial' && (
                  <>
                    <span className="text-slate-300">·</span>
                    <span className="text-amber-700 font-medium">
                      试用 AI 剩余 {appInfo.trial_remaining}/{appInfo.trial_limit} 次
                    </span>
                  </>
                )}
              </div>
              <button
                onClick={() => setShowImportModal(true)}
                className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800 active:scale-95 transition shrink-0"
              >
                <Plus className="w-3.5 h-3.5" /> 导入资料
              </button>
            </div>

            {/* Book / Article List */}
            <section className="space-y-3">
              <div className="flex items-center justify-between px-1">
                <h2 className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
                  我的书库 ({documents.length})
                </h2>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {documents.map((doc) => {
                  const pct = doc.paragraph_count
                    ? Math.min(100, Math.round(((doc.last_paragraph_index + 1) / doc.paragraph_count) * 100))
                    : 0;
                  return (
                    <div
                      key={doc.id}
                      onClick={() => onOpenDocument(doc.id)}
                      className="group bg-white rounded-2xl border border-slate-200/80 p-4 active:scale-[0.99] hover:border-amber-400 hover:shadow-sm transition cursor-pointer flex items-start justify-between gap-3"
                    >
                      <div className="flex items-start gap-3 min-w-0 flex-1">
                        <div className="w-10 h-10 rounded-xl bg-amber-50 text-amber-700 flex items-center justify-center shrink-0 mt-0.5">
                          <FileText className="w-5 h-5" />
                        </div>
                        <div className="min-w-0 flex-1">
                          <h3 className="font-semibold text-slate-900 text-sm sm:text-base line-clamp-1 group-hover:text-amber-700 transition">
                            {doc.title}
                          </h3>
                          <div className="flex flex-wrap items-center gap-2 mt-1 text-xs text-slate-500">
                            <span className="uppercase px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 font-medium text-[10px]">
                              {doc.source_type}
                            </span>
                            <span>{doc.total_words.toLocaleString()} 词</span>
                            <span>·</span>
                            <span>{doc.domain}</span>
                          </div>
                          {doc.paragraph_count ? (
                            <div className="mt-2.5 flex items-center gap-2">
                              <div className="flex-1 h-1.5 bg-slate-100 rounded-full overflow-hidden">
                                <div
                                  className="h-full bg-amber-500 rounded-full"
                                  style={{ width: `${pct}%` }}
                                />
                              </div>
                              <span className="text-[10px] text-slate-400 font-mono">{pct}%</span>
                            </div>
                          ) : null}
                        </div>
                      </div>
                      <button
                        onClick={(e) => handleDelete(e, doc.id)}
                        title="删除"
                        className="p-2 text-slate-300 hover:text-red-600 rounded-lg hover:bg-red-50 transition shrink-0"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  );
                })}
              </div>
            </section>
          </>
        )}
      </main>

      {/* Mobile Bottom 3-Tab Bar */}
      <nav className="md:hidden fixed bottom-0 inset-x-0 z-30 bg-white/95 backdrop-blur border-t border-slate-200 pb-safe">
        <div className="grid grid-cols-3 h-14">
          {[
            { id: 'library', label: '我的书库', icon: Library },
            { id: 'discover', label: '发现', icon: Compass },
            { id: 'vocab', label: '复习', icon: BookMarked },
          ].map((tab) => {
            const Icon = tab.icon;
            const active = pageTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setPageTab(tab.id as typeof pageTab)}
                className={`flex flex-col items-center justify-center gap-0.5 text-[11px] transition ${
                  active ? 'text-amber-600 font-semibold' : 'text-slate-500'
                }`}
              >
                <Icon className={`w-5 h-5 ${active ? 'text-amber-600' : 'text-slate-400'}`} />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>
      </nav>

      {/* Import Drawer / Modal */}
      {showImportModal && (
        <div className="fixed inset-0 z-50 bg-black/45 backdrop-blur-xs flex items-end sm:items-center justify-center sm:p-4">
          <div className="bg-white rounded-t-3xl sm:rounded-2xl border border-slate-200 shadow-2xl w-full max-w-lg p-5 sm:p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-slate-900">导入英文资料</h2>
              <button
                onClick={() => setShowImportModal(false)}
                className="p-1.5 rounded-full hover:bg-slate-100 text-slate-500"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex bg-slate-100 p-0.5 rounded-xl text-xs">
                {[
                  { id: 'file', label: '上传文件' },
                  { id: 'url', label: '网页链接' },
                  { id: 'text', label: '粘贴文本' },
                ].map((t) => (
                  <button
                    key={t.id}
                    onClick={() => setImportTab(t.id as typeof importTab)}
                    className={`px-3 py-1.5 rounded-lg transition ${
                      importTab === t.id ? 'bg-white shadow-xs font-medium text-slate-900' : 'text-slate-600'
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
              </div>

              <select
                value={domain}
                onChange={(e) => setDomain(e.target.value)}
                className="text-xs border border-slate-200 rounded-xl px-2.5 py-1.5 bg-slate-50"
              >
                <option value="economics">经济 / 金融</option>
                <option value="political_economy">政治 / 治理</option>
                <option value="industry_research">产业研究</option>
                <option value="technology">科技 / AI</option>
                <option value="general">通用 / 文学</option>
              </select>
            </div>

            {error && (
              <div className="text-xs text-red-700 bg-red-50 border border-red-200 rounded-xl px-3 py-2">
                {error}
              </div>
            )}

            {importTab === 'file' && (
              <div
                onClick={() => fileRef.current?.click()}
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  handleFileChange(e.dataTransfer.files);
                }}
                className="border-2 border-dashed border-slate-200 hover:border-amber-400 rounded-2xl p-8 text-center cursor-pointer transition bg-slate-50/60"
              >
                <Upload className="w-7 h-7 text-slate-400 mx-auto mb-2" />
                <p className="text-sm font-medium text-slate-700">
                  {loading ? '正在解析文档...' : '点击选择文件（支持拖拽）'}
                </p>
                <p className="text-xs text-slate-400 mt-1">TXT、Markdown、EPUB、文本型 PDF</p>
                <input
                  ref={fileRef}
                  type="file"
                  accept=".txt,.md,.pdf,.epub"
                  className="hidden"
                  onChange={(e) => handleFileChange(e.target.files)}
                />
              </div>
            )}

            {importTab === 'url' && (
              <form onSubmit={handleUrlImport} className="space-y-3">
                <div className="relative">
                  <Globe className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="url"
                    required
                    value={urlInput}
                    onChange={(e) => setUrlInput(e.target.value)}
                    placeholder="粘贴英文文章网页链接..."
                    className="w-full pl-9 pr-3 py-2.5 text-sm border border-slate-200 rounded-xl"
                  />
                </div>
                <button
                  type="submit"
                  disabled={loading}
                  className="w-full py-2.5 text-sm font-medium bg-slate-900 text-white rounded-xl hover:bg-slate-800 disabled:opacity-50"
                >
                  {loading ? '提取正文中...' : '提取并开始阅读'}
                </button>
              </form>
            )}

            {importTab === 'text' && (
              <form onSubmit={handleTextImport} className="space-y-3">
                <input
                  type="text"
                  value={textTitle}
                  onChange={(e) => setTextTitle(e.target.value)}
                  placeholder="标题（可选）"
                  className="w-full px-3 py-2 text-sm border border-slate-200 rounded-xl"
                />
                <textarea
                  rows={5}
                  required
                  value={textBody}
                  onChange={(e) => setTextBody(e.target.value)}
                  placeholder="粘贴英文段落或文章..."
                  className="w-full px-3 py-2 text-sm border border-slate-200 rounded-xl"
                />
                <button
                  type="submit"
                  disabled={loading}
                  className="w-full py-2.5 text-sm font-medium bg-slate-900 text-white rounded-xl hover:bg-slate-800 disabled:opacity-50"
                >
                  {loading ? '导入中...' : '开始阅读'}
                </button>
              </form>
            )}
          </div>
        </div>
      )}

      {showSettings && (
        <SettingsModal
          profile={profile}
          appInfo={appInfo}
          onProfileChange={onProfileChange}
          onClose={() => setShowSettings(false)}
        />
      )}
      {showDownloadModal && appInfo && (
        <DownloadModal appInfo={appInfo} onClose={() => setShowDownloadModal(false)} />
      )}
    </div>
  );
};
