import React, { useEffect, useRef, useState } from 'react';
import {
  BarChart3,
  BookMarked,
  CheckCircle2,
  Download,
  Plus,
  RotateCw,
  Search,
  Sparkles,
  Upload,
} from 'lucide-react';
import { API_ORIGIN, api } from '../api';
import type { LearningStats, VocabItem } from '../types';

export const VocabAndStatsView: React.FC = () => {
  const [stats, setStats] = useState<LearningStats | null>(null);
  const [vocab, setVocab] = useState<VocabItem[]>([]);
  const [reviewQueue, setReviewQueue] = useState<VocabItem[]>([]);
  const [reviewIdx, setReviewIdx] = useState(0);
  const [showAnswer, setShowAnswer] = useState(false);

  const [filterMastery, setFilterMastery] = useState<number | undefined>(undefined);
  const [searchQ, setSearchQ] = useState('');

  // Quick dictionary lookup + AI explanation
  const [quickQuery, setQuickQuery] = useState('');
  const [quickResult, setQuickResult] = useState<{
    lemma: string;
    phonetic: string;
    zh_short: string;
    zh_detail: string;
    cefr: string;
    zipf: number;
    aiMeaning?: string;
    aiExplanation?: string;
  } | null>(null);
  const [quickAiLoading, setQuickAiLoading] = useState(false);

  // Manual add word/phrase
  const [newWord, setNewWord] = useState('');
  const [newMeaning, setNewMeaning] = useState('');
  const [newCefr, setNewCefr] = useState('');
  const [dictMsg, setDictMsg] = useState('');
  const dictFileRef = useRef<HTMLInputElement>(null);

  const loadAll = async () => {
    const [s, v, r] = await Promise.all([
      api.getStats(),
      api.listVocabulary(filterMastery, searchQ),
      api.getReviewQueue(15),
    ]);
    setStats(s);
    setVocab(v);
    setReviewQueue(r);
  };

  useEffect(() => {
    loadAll();
  }, [filterMastery, searchQ]);

  const handleAddManual = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newWord.trim() || !newMeaning.trim()) return;
    await api.addDictEntry({
      word: newWord.trim(),
      zh_short: newMeaning.trim(),
      cefr: newCefr.trim(),
      add_to_learning: true,
    });
    setDictMsg(`已将「${newWord.trim()}」加入本地词典与学习词库！`);
    setNewWord('');
    setNewMeaning('');
    setNewCefr('');
    loadAll();
  };

  const handleDictFileUpload = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    try {
      const res = await api.importDictFile(files[0]);
      setDictMsg(`成功导入 ${res.imported_count.toLocaleString()} 条本地词库词条！`);
      loadAll();
    } catch (e: unknown) {
      setDictMsg(e instanceof Error ? e.message : '导入失败');
    }
  };

  const handleReviewAction = async (item: VocabItem, newMastery: number) => {
    await api.updateWordMastery(item.lemma, newMastery);
    setShowAnswer(false);
    if (reviewIdx + 1 < reviewQueue.length) {
      setReviewIdx(reviewIdx + 1);
    } else {
      setReviewIdx(0);
      loadAll();
    }
  };

  const handleQuickLookup = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickQuery.trim()) return;
    const res = await api.lookupWord(quickQuery.trim());
    setQuickResult({
      lemma: res.lemma,
      phonetic: res.phonetic,
      zh_short: res.zh_short,
      zh_detail: res.zh_detail,
      cefr: res.cefr,
      zipf: res.zipf,
    });
  };

  const handleQuickAI = async () => {
    if (!quickResult) return;
    setQuickAiLoading(true);
    try {
      const res = await api.selectionAI(
        quickResult.lemma,
        `Explain the English word or phrase "${quickResult.lemma}" with common collocations and an example sentence.`,
        'phrase'
      );
      setQuickResult((prev) =>
        prev
          ? {
              ...prev,
              aiMeaning: res.meaning,
              aiExplanation: res.explanation,
            }
          : null
      );
    } finally {
      setQuickAiLoading(false);
    }
  };

  const currentCard = reviewQueue[reviewIdx];

  return (
    <div className="space-y-8">
      {/* Quick Dictionary & AI Word Search */}
      <section className="bg-white rounded-2xl border border-slate-200/80 p-5 space-y-3">
        <form onSubmit={handleQuickLookup} className="flex gap-2">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={quickQuery}
              onChange={(e) => setQuickQuery(e.target.value)}
              placeholder="快捷查词 / 短语（支持 59,000+ 离线词典 + AI 深度释义）..."
              className="w-full pl-9 pr-3 py-2 text-sm border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-amber-500/30"
            />
          </div>
          <button
            type="submit"
            className="px-4 py-2 rounded-xl bg-slate-900 text-white text-xs font-medium hover:bg-slate-800 shrink-0"
          >
            查词
          </button>
        </form>

        {quickResult && (
          <div className="rounded-xl bg-slate-50 border border-slate-200/70 p-4 space-y-2 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-baseline gap-2">
                <span className="text-lg font-bold text-slate-900">{quickResult.lemma}</span>
                {quickResult.phonetic && <span className="text-slate-500">{quickResult.phonetic}</span>}
                {quickResult.cefr && (
                  <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 font-medium">
                    {quickResult.cefr}
                  </span>
                )}
                <span className="text-slate-400">Zipf {quickResult.zipf}</span>
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={handleQuickAI}
                  disabled={quickAiLoading}
                  className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-amber-600 text-white hover:bg-amber-700 disabled:opacity-50"
                >
                  <Sparkles className="w-3 h-3" />
                  {quickAiLoading ? 'AI 解析中...' : 'AI 深度释义'}
                </button>
                <button
                  onClick={() => api.updateWordMastery(quickResult.lemma, 2).then(loadAll)}
                  className="px-2.5 py-1 rounded-lg border border-slate-200 bg-white hover:bg-slate-100"
                >
                  + 加入学习词库
                </button>
              </div>
            </div>
            <p className="text-sm font-medium text-slate-800">
              {quickResult.zh_short || '离线词典未收录，可点击右侧「AI 深度释义」'}
            </p>
            {quickResult.zh_detail && (
              <p className="text-slate-600 whitespace-pre-line leading-relaxed">{quickResult.zh_detail}</p>
            )}
            {quickResult.aiMeaning && (
              <div className="mt-2 p-3 rounded-lg bg-amber-50 border border-amber-200 space-y-1">
                <div className="font-semibold text-amber-900">AI 解析：{quickResult.aiMeaning}</div>
                <p className="text-amber-800 leading-relaxed">{quickResult.aiExplanation}</p>
              </div>
            )}
          </div>
        )}
      </section>
      {/* Stats Dashboard */}
      {stats && (
        <section className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="bg-white rounded-2xl border border-slate-200/80 p-4">
            <div className="text-xs text-slate-500 flex items-center gap-1.5">
              <BarChart3 className="w-3.5 h-3.5 text-amber-600" /> 书库总词数
            </div>
            <div className="text-2xl font-bold text-slate-900 mt-1">
              {stats.library_total_words.toLocaleString()}
            </div>
            <div className="text-[11px] text-slate-400 mt-0.5">
              共 {stats.documents_count} 篇文档 / 书籍
            </div>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200/80 p-4">
            <div className="text-xs text-slate-500">已掌握词汇</div>
            <div className="text-2xl font-bold text-emerald-600 mt-1">
              {(stats.mastery_breakdown[4] || 0) + (stats.mastery_breakdown[3] || 0)}
            </div>
            <div className="text-[11px] text-slate-400 mt-0.5">
              学习中 {(stats.mastery_breakdown[2] || 0) + (stats.mastery_breakdown[1] || 0)} · 生词{' '}
              {stats.mastery_breakdown[0] || 0}
            </div>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200/80 p-4">
            <div className="text-xs text-slate-500">本地词典 & 短语库</div>
            <div className="text-2xl font-bold text-slate-900 mt-1">
              {stats.dictionary_entries_count.toLocaleString()}
            </div>
            <div className="text-[11px] text-slate-400 mt-0.5">支持手动补充与 CSV/JSON 导入</div>
          </div>

          <div className="bg-white rounded-2xl border border-slate-200/80 p-4">
            <div className="text-xs text-slate-500">累计查词 / AI 缓存</div>
            <div className="text-2xl font-bold text-amber-600 mt-1">
              {stats.total_lookups} <span className="text-sm font-normal text-slate-400">/ {stats.ai_cache_count}</span>
            </div>
            <div className="text-[11px] text-slate-400 mt-0.5">命中缓存 0 Token 消耗</div>
          </div>
        </section>
      )}

      {/* Flashcard Micro-Review */}
      <section className="bg-white rounded-2xl border border-slate-200/80 p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-semibold text-slate-900 flex items-center gap-2 text-sm">
            <Sparkles className="w-4 h-4 text-amber-600" /> 语境闪卡微复习 ({reviewQueue.length} 词待巩固)
          </h3>
          {reviewQueue.length > 0 && (
            <span className="text-xs text-slate-400">
              {reviewIdx + 1} / {reviewQueue.length}
            </span>
          )}
        </div>

        {!currentCard ? (
          <div className="py-8 text-center text-xs text-slate-400">
            暂无待复习的生词，去阅读几段英文并点击查词吧！
          </div>
        ) : (
          <div className="max-w-xl mx-auto text-center space-y-4 py-2">
            <div>
              <div className="text-2xl font-bold text-slate-900">{currentCard.lemma}</div>
              {currentCard.phonetic && (
                <div className="text-xs text-slate-400 mt-1">{currentCard.phonetic}</div>
              )}
            </div>

            {currentCard.example_sentence && (
              <p className="text-sm text-slate-600 italic bg-slate-50 rounded-xl px-4 py-3 leading-relaxed">
                “{currentCard.example_sentence}”
              </p>
            )}

            {!showAnswer ? (
              <button
                onClick={() => setShowAnswer(true)}
                className="px-5 py-2 rounded-xl bg-slate-900 text-white text-xs font-medium hover:bg-slate-800"
              >
                显示释义
              </button>
            ) : (
              <div className="space-y-4">
                <div className="text-base font-medium text-amber-700">
                  {currentCard.custom_meaning || currentCard.zh_short || '(暂无本地释义)'}
                </div>
                <div className="flex items-center justify-center gap-3">
                  <button
                    onClick={() => handleReviewAction(currentCard, 4)}
                    className="flex items-center gap-1 px-4 py-2 rounded-xl bg-emerald-600 text-white text-xs font-medium hover:bg-emerald-700"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" /> 记住了（标熟）
                  </button>
                  <button
                    onClick={() => handleReviewAction(currentCard, 2)}
                    className="flex items-center gap-1 px-4 py-2 rounded-xl bg-amber-100 text-amber-800 text-xs font-medium hover:bg-amber-200"
                  >
                    <RotateCw className="w-3.5 h-3.5" /> 再练练
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </section>

      {/* Manual Dictionary / Phrase Supplement & Bulk Import */}
      <section className="bg-white rounded-2xl border border-slate-200/80 p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="font-semibold text-slate-900 flex items-center gap-2 text-sm">
            <BookMarked className="w-4 h-4 text-amber-600" /> 本地单词 / 短语库补充与词典导入
          </h3>
          <div className="flex items-center gap-2">
            <button
              onClick={() => dictFileRef.current?.click()}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-medium hover:bg-slate-50"
            >
              <Upload className="w-3.5 h-3.5" /> 导入本地词典 (CSV / JSON)
            </button>
            <input
              ref={dictFileRef}
              type="file"
              accept=".csv,.json"
              className="hidden"
              onChange={(e) => handleDictFileUpload(e.target.files)}
            />
            <a
              href={`${API_ORIGIN}/api/v1/vocabulary/export?format=md`}
              className="flex items-center gap-1 px-3 py-1.5 rounded-xl bg-slate-900 text-white text-xs font-medium hover:bg-slate-800"
            >
              <Download className="w-3.5 h-3.5" /> 导出 Markdown
            </a>
            <a
              href={`${API_ORIGIN}/api/v1/vocabulary/export?format=csv`}
              className="flex items-center gap-1 px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-medium hover:bg-slate-50"
            >
              导出 CSV
            </a>
          </div>
        </div>

        <form onSubmit={handleAddManual} className="grid grid-cols-1 md:grid-cols-12 gap-2 text-xs">
          <input
            type="text"
            required
            placeholder="英文单词或短语（如：fiscal cliff）"
            value={newWord}
            onChange={(e) => setNewWord(e.target.value)}
            className="md:col-span-4 px-3 py-2 border border-slate-200 rounded-xl"
          />
          <input
            type="text"
            required
            placeholder="中文简短释义（如：财政悬崖）"
            value={newMeaning}
            onChange={(e) => setNewMeaning(e.target.value)}
            className="md:col-span-5 px-3 py-2 border border-slate-200 rounded-xl"
          />
          <input
            type="text"
            placeholder="CEFR (可选)"
            value={newCefr}
            onChange={(e) => setNewCefr(e.target.value)}
            className="md:col-span-1 px-2 py-2 border border-slate-200 rounded-xl"
          />
          <button
            type="submit"
            className="md:col-span-2 flex items-center justify-center gap-1 px-3 py-2 rounded-xl bg-amber-600 text-white font-medium hover:bg-amber-700"
          >
            <Plus className="w-3.5 h-3.5" /> 手动添加
          </button>
        </form>

        {dictMsg && (
          <div className="text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-xl px-3 py-2">
            {dictMsg}
          </div>
        )}

        {/* Vocabulary List */}
        <div className="pt-2 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="relative flex-1 max-w-xs">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                placeholder="搜索个人词库..."
                className="w-full pl-8 pr-3 py-1.5 text-xs border border-slate-200 rounded-xl"
              />
            </div>
            <div className="flex gap-1 text-xs">
              {[
                { label: '全部', val: undefined },
                { label: '不认识', val: 0 },
                { label: '学习中', val: 2 },
                { label: '已掌握', val: 4 },
              ].map((t) => (
                <button
                  key={t.label}
                  onClick={() => setFilterMastery(t.val)}
                  className={`px-2.5 py-1 rounded-lg border ${
                    filterMastery === t.val
                      ? 'bg-slate-900 text-white border-slate-900'
                      : 'border-slate-200 text-slate-600'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>
          </div>

          <div className="divide-y divide-slate-100 max-h-80 overflow-y-auto">
            {vocab.map((v) => (
              <div key={v.lemma} className="py-2.5 flex items-center justify-between gap-4 text-xs">
                <div className="min-w-0">
                  <span className="font-semibold text-slate-900 text-sm">{v.lemma}</span>
                  <span className="ml-2 text-slate-600">
                    {v.custom_meaning || v.zh_short || '(未填释义)'}
                  </span>
                  {v.cefr && (
                    <span className="ml-2 px-1.5 py-0.5 rounded bg-amber-50 text-amber-700 text-[10px]">
                      {v.cefr}
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-2 shrink-0 text-slate-400">
                  <span>查 {v.lookup_count} 次</span>
                  <button
                    onClick={() => api.updateWordMastery(v.lemma, v.mastery === 4 ? 2 : 4).then(loadAll)}
                    className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${
                      v.mastery >= 3
                        ? 'bg-emerald-100 text-emerald-700'
                        : 'bg-amber-100 text-amber-700'
                    }`}
                  >
                    {v.mastery >= 3 ? '已掌握' : '学习中'}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
};
