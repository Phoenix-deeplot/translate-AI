import React, { useEffect, useState } from 'react';
import { Book, Compass, Download, ExternalLink, Plus, Rss, Search, Trash2 } from 'lucide-react';
import { api } from '../api';
import type { ArxivItem, BookItem, ContentSource, RssItem } from '../types';

interface SourcesHubProps {
  onImported: (docId: number) => void;
}

export const SourcesHub: React.FC<SourcesHubProps> = ({ onImported }) => {
  const [sources, setSources] = useState<ContentSource[]>([]);
  const [selectedSource, setSelectedSource] = useState<ContentSource | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [arxivItems, setArxivItems] = useState<ArxivItem[]>([]);
  const [bookItems, setBookItems] = useState<BookItem[]>([]);
  const [rssItems, setRssItems] = useState<RssItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [importingUrl, setImportingUrl] = useState<string | null>(null);
  const [error, setError] = useState('');

  // Add custom RSS form
  const [showAdd, setShowAdd] = useState(false);
  const [newName, setNewName] = useState('');
  const [newUrl, setNewUrl] = useState('');
  const [newCat, setNewCat] = useState('economics');

  const loadSources = async () => {
    const list = await api.listSources();
    setSources(list);
    if (list.length > 0 && !selectedSource) {
      handleSelectSource(list[0]);
    }
  };

  useEffect(() => {
    loadSources();
  }, []);

  const handleSelectSource = async (src: ContentSource, customQuery?: string) => {
    setSelectedSource(src);
    setError('');
    setLoading(true);
    setArxivItems([]);
    setBookItems([]);
    setRssItems([]);
    const q = customQuery ?? src.url_or_query;
    try {
      if (src.source_type === 'arxiv') {
        setArxivItems(await api.searchArxiv(q));
      } else if (src.source_type === 'gutendex') {
        setBookItems(await api.searchBooks(q));
      } else {
        setRssItems(await api.fetchRss(src.id));
      }
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '加载源失败');
    } finally {
      setLoading(false);
    }
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedSource || !searchQuery.trim()) return;
    handleSelectSource(selectedSource, searchQuery.trim());
  };

  const handleImportRemote = async (
    title: string,
    url: string,
    format: 'url' | 'pdf' | 'epub' | 'txt',
    domain: string
  ) => {
    setImportingUrl(url);
    setError('');
    try {
      const doc = await api.importRemote({ title, url, format, domain });
      onImported(doc.id);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : '导入失败');
    } finally {
      setImportingUrl(null);
    }
  };

  const handleAddSource = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim() || !newUrl.trim()) return;
    const created = await api.createSource({
      name: newName.trim(),
      category: newCat,
      source_type: 'rss',
      url_or_query: newUrl.trim(),
    });
    setNewName('');
    setNewUrl('');
    setShowAdd(false);
    await loadSources();
    handleSelectSource(created);
  };

  const handleDeleteSource = async (e: React.MouseEvent, id: number) => {
    e.stopPropagation();
    await api.deleteSource(id);
    const list = await api.listSources();
    setSources(list);
    if (selectedSource?.id === id) {
      setSelectedSource(list[0] || null);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
      {/* Left Source List */}
      <aside className="lg:col-span-4 space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
            <Compass className="w-3.5 h-3.5 text-amber-600" /> 订阅与书源
          </h3>
          <button
            onClick={() => setShowAdd(!showAdd)}
            className="text-xs flex items-center gap-1 px-2 py-1 rounded-lg bg-slate-900 text-white hover:bg-slate-800"
          >
            <Plus className="w-3 h-3" /> 添加源
          </button>
        </div>

        {showAdd && (
          <form
            onSubmit={handleAddSource}
            className="bg-white rounded-xl border border-slate-200 p-3 space-y-2 text-xs"
          >
            <input
              type="text"
              required
              placeholder="源名称（如：IMF Blog）"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              className="w-full px-2.5 py-1.5 border border-slate-200 rounded-lg"
            />
            <input
              type="url"
              required
              placeholder="RSS / Atom 地址"
              value={newUrl}
              onChange={(e) => setNewUrl(e.target.value)}
              className="w-full px-2.5 py-1.5 border border-slate-200 rounded-lg"
            />
            <div className="flex items-center justify-between gap-2">
              <select
                value={newCat}
                onChange={(e) => setNewCat(e.target.value)}
                className="px-2 py-1 border border-slate-200 rounded-lg bg-slate-50"
              >
                <option value="economics">经济金融</option>
                <option value="political_economy">政治治理</option>
                <option value="industry_research">产业研究</option>
                <option value="technology">科技前沿</option>
              </select>
              <button
                type="submit"
                className="px-3 py-1 bg-amber-600 text-white rounded-lg font-medium"
              >
                保存
              </button>
            </div>
          </form>
        )}

        <div className="flex lg:flex-col gap-2 overflow-x-auto pb-1 lg:pb-0">
          {sources.map((src) => (
            <div
              key={src.id}
              onClick={() => handleSelectSource(src)}
              className={`group flex items-center justify-between px-3 py-2 rounded-full lg:rounded-xl border cursor-pointer transition text-xs sm:text-sm shrink-0 lg:shrink ${
                selectedSource?.id === src.id
                  ? 'bg-amber-50/90 border-amber-400 text-amber-950 font-medium'
                  : 'bg-white border-slate-200/80 hover:border-amber-300 text-slate-700'
              }`}
            >
              <div className="flex items-center gap-2 min-w-0">
                {src.source_type === 'gutendex' ? (
                  <Book className="w-3.5 h-3.5 text-amber-600 shrink-0" />
                ) : (
                  <Rss className="w-3.5 h-3.5 text-amber-600 shrink-0" />
                )}
                <span className="truncate max-w-[160px] lg:max-w-none">{src.name}</span>
              </div>
              <button
                onClick={(e) => handleDeleteSource(e, src.id)}
                className="hidden lg:block opacity-0 group-hover:opacity-100 p-1 text-slate-400 hover:text-red-600"
                title="移除源"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          ))}
        </div>
      </aside>

      {/* Right Feed / Search Results */}
      <section className="lg:col-span-8 space-y-4">
        {selectedSource && (selectedSource.source_type === 'arxiv' || selectedSource.source_type === 'gutendex') && (
          <form onSubmit={handleSearchSubmit} className="flex gap-2">
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder={
                  selectedSource.source_type === 'arxiv'
                    ? '输入英文关键词搜索 arXiv 论文（如：monetary policy, LLM agents）...'
                    : '输入书名或作者搜索 Gutenberg 原版书（如：Adam Smith, Keynes）...'
                }
                className="w-full pl-9 pr-3 py-2 text-sm bg-white border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-amber-500/30"
              />
            </div>
            <button
              type="submit"
              className="px-4 py-2 text-sm font-medium bg-slate-900 text-white rounded-xl hover:bg-slate-800"
            >
              搜索
            </button>
          </form>
        )}

        {error && (
          <div className="text-xs text-red-700 bg-red-50 border border-red-200 rounded-xl px-3 py-2">
            {error}
          </div>
        )}

        {loading ? (
          <div className="bg-white rounded-2xl border border-slate-200/80 p-12 text-center text-sm text-slate-400">
            正在拉取最新英文资源...
          </div>
        ) : (
          <div className="space-y-3">
            {arxivItems.map((item, i) => (
              <div key={i} className="bg-white rounded-xl border border-slate-200/80 p-4 space-y-2">
                <div className="flex items-start justify-between gap-3">
                  <h4 className="font-semibold text-slate-900 text-sm leading-snug">{item.title}</h4>
                  <span className="text-[11px] text-slate-400 shrink-0">{item.published}</span>
                </div>
                <p className="text-xs text-slate-500">{item.authors}</p>
                <p className="text-xs text-slate-600 leading-relaxed">{item.summary}</p>
                <div className="flex items-center gap-2 pt-1">
                  {item.pdf_url && (
                    <button
                      disabled={importingUrl === item.pdf_url}
                      onClick={() =>
                        handleImportRemote(
                          item.title,
                          item.pdf_url,
                          'pdf',
                          selectedSource?.category || 'papers'
                        )
                      }
                      className="flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-medium bg-amber-600 text-white hover:bg-amber-700 disabled:opacity-50"
                    >
                      <Download className="w-3.5 h-3.5" />
                      {importingUrl === item.pdf_url ? '下载解析中...' : '一键导入 PDF 阅读'}
                    </button>
                  )}
                  <a
                    href={item.abs_url}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs text-slate-600 hover:bg-slate-100"
                  >
                    <ExternalLink className="w-3 h-3" /> 原网页
                  </a>
                </div>
              </div>
            ))}

            {bookItems.map((book) => {
              const targetUrl = book.epub_url || book.txt_url;
              const fmt = book.epub_url ? 'epub' : 'txt';
              return (
                <div
                  key={book.id}
                  className="bg-white rounded-xl border border-slate-200/80 p-4 flex items-center justify-between gap-4"
                >
                  <div className="min-w-0">
                    <h4 className="font-semibold text-slate-900 text-sm truncate">{book.title}</h4>
                    <p className="text-xs text-slate-500 mt-0.5">{book.authors || 'Unknown Author'}</p>
                    <p className="text-[11px] text-slate-400 mt-1 truncate">
                      {book.subjects.join(' · ')}
                    </p>
                  </div>
                  <button
                    disabled={importingUrl === targetUrl}
                    onClick={() => handleImportRemote(book.title, targetUrl, fmt, 'books')}
                    className="shrink-0 flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-medium bg-amber-600 text-white hover:bg-amber-700 disabled:opacity-50"
                  >
                    <Download className="w-3.5 h-3.5" />
                    {importingUrl === targetUrl ? '导入中...' : `导入 ${fmt.toUpperCase()}`}
                  </button>
                </div>
              );
            })}

            {rssItems.map((item, i) => (
              <div key={i} className="bg-white rounded-xl border border-slate-200/80 p-4 space-y-2">
                <div className="flex items-start justify-between gap-3">
                  <h4 className="font-semibold text-slate-900 text-sm leading-snug">{item.title}</h4>
                  <span className="text-[11px] text-slate-400 shrink-0">{item.published}</span>
                </div>
                <div className="flex items-center gap-2 pt-1">
                  <button
                    disabled={importingUrl === item.link}
                    onClick={() =>
                      handleImportRemote(
                        item.title,
                        item.link,
                        'url',
                        selectedSource?.category || 'general'
                      )
                    }
                    className="flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-medium bg-amber-600 text-white hover:bg-amber-700 disabled:opacity-50"
                  >
                    <Download className="w-3.5 h-3.5" />
                    {importingUrl === item.link ? '提取正文中...' : '提取正文并阅读'}
                  </button>
                  <a
                    href={item.link}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs text-slate-600 hover:bg-slate-100"
                  >
                    <ExternalLink className="w-3 h-3" /> 原文
                  </a>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
};
