import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  ArrowLeft,
  BookOpenCheck,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  HelpCircle,
  Languages,
  List,
  Moon,
  SlidersHorizontal,
  Sparkles,
  Sun,
  X,
} from 'lucide-react';
import { api } from '../api';
import type {
  AppInfo,
  DocumentReaderResponse,
  LLMProfileInfo,
  ParagraphAnalysisAI,
  ParagraphItem,
  ReaderTheme,
  TocItem,
  UserProfile,
  WordAnnotation,
  WordContextAI,
  WordDetail,
} from '../types';

interface ReaderViewProps {
  docId: number;
  profile: UserProfile;
  appInfo?: AppInfo | null;
  onRefreshAppInfo?: () => void;
  onProfileChange: (next: UserProfile) => void;
  onBack: () => void;
}

const PAGE_SIZE = 20;

const MASTERY_LABELS: Record<number, { label: string; color: string }> = {
  0: { label: '不认识', color: 'bg-rose-100 text-rose-700' },
  1: { label: '有印象', color: 'bg-orange-100 text-orange-700' },
  2: { label: '学习中', color: 'bg-amber-100 text-amber-700' },
  3: { label: '基本认识', color: 'bg-emerald-100 text-emerald-700' },
  4: { label: '已掌握', color: 'bg-teal-100 text-teal-700' },
};

const WORD_SPLIT_RE = /([A-Za-z]+(?:[-'][A-Za-z]+)*)/g;

const THEME_TOKENS: Record<
  ReaderTheme,
  {
    page: string;
    header: string;
    card: string;
    muted: string;
    rtWord: string;
    rtPhrase: string;
    kbd: string;
    border: string;
  }
> = {
  paper: {
    page: 'bg-[#f6f1e7] text-[#261f18]',
    header: 'bg-[#f6f1e7]/95 border-[#dfd4be]',
    card: 'bg-[#fbf8f1] border-[#d8cbb4] text-[#261f18]',
    muted: 'text-[#665746]',
    rtWord: 'text-[#5b4936]',
    rtPhrase: 'text-[#6d4282]',
    kbd: 'bg-[#e7decb] text-[#3a2f24]',
    border: 'border-[#dfd4be]',
  },
  light: {
    page: 'bg-[#fcfcfd] text-[#111827]',
    header: 'bg-white/95 border-slate-200',
    card: 'bg-white border-slate-200 text-slate-900',
    muted: 'text-slate-600',
    rtWord: 'text-slate-600',
    rtPhrase: 'text-violet-700',
    kbd: 'bg-slate-200 text-slate-800',
    border: 'border-slate-200',
  },
  dark: {
    page: 'bg-[#14171d] text-[#e2e8f0]',
    header: 'bg-[#1a1e26]/95 border-slate-700/80',
    card: 'bg-[#1e232d] border-slate-700 text-[#e2e8f0]',
    muted: 'text-[#9aa7bd]',
    rtWord: 'text-[#a5b4cc]',
    rtPhrase: 'text-[#c4b5fd]',
    kbd: 'bg-slate-700 text-slate-100',
    border: 'border-slate-700/80',
  },
};

interface ParagraphBlockProps {
  para: ParagraphItem;
  showChapter: boolean;
  fontSize: number;
  theme: ReaderTheme;
  selectedLemma?: string;
  translation?: string;
  showTranslation: boolean;
  translating: boolean;
  onWordClick: (word: string, paragraphText: string, ann?: WordAnnotation) => void;
  onQuickMaster: (lemma: string, zipf: number, sentence: string) => void;
  onHoverWord: (ann: WordAnnotation | null, rect?: DOMRect) => void;
  onToggleTranslate: (para: ParagraphItem) => void;
  onAnalyze: (para: ParagraphItem) => void;
}

const ParagraphBlock = React.memo<ParagraphBlockProps>(
  ({
    para,
    showChapter,
    fontSize,
    theme,
    selectedLemma,
    translation,
    showTranslation,
    translating,
    onWordClick,
    onQuickMaster,
    onHoverWord,
    onToggleTranslate,
    onAnalyze,
  }) => {
    const parts: React.ReactNode[] = [];
    let cursor = 0;
    const sorted = [...para.annotations].sort((a, b) => a.start - b.start);

    const renderPlainSegment = (segment: string, keyPrefix: string) => {
      const tokens = segment.split(WORD_SPLIT_RE);
      return tokens.map((tok, idx) => {
        if (idx % 2 === 1) {
          return (
            <span
              key={`${keyPrefix}-${idx}`}
              onClick={() => onWordClick(tok, para.text)}
              className="word-token"
            >
              {tok}
            </span>
          );
        }
        return <React.Fragment key={`${keyPrefix}-${idx}`}>{tok}</React.Fragment>;
      });
    };

    for (const ann of sorted) {
      if (ann.start > cursor) {
        parts.push(
          <React.Fragment key={`seg-${cursor}`}>
            {renderPlainSegment(para.text.slice(cursor, ann.start), `p-${para.id}-${cursor}`)}
          </React.Fragment>
        );
      }

      const isSelected = selectedLemma === ann.lemma;

      if (ann.display === 'ruby') {
        const inlineGlossColor =
          ann.tier === 'phrase'
            ? theme === 'dark'
              ? 'text-[#a78bfa]/75'
              : theme === 'paper'
              ? 'text-[#7b528c]/75'
              : 'text-violet-700/75'
            : theme === 'dark'
            ? 'text-[#d4a359]/80'
            : theme === 'paper'
            ? 'text-[#8c6230]/80'
            : 'text-amber-800/75';

        const wordUnderline =
          ann.tier === 'phrase'
            ? theme === 'dark'
              ? 'border-b border-[#a78bfa]/35'
              : 'border-b border-violet-500/30'
            : theme === 'dark'
            ? 'border-b border-[#d4a359]/35'
            : 'border-b border-amber-600/30';

        parts.push(
          <span
            key={`ann-${ann.start}`}
            className={`group/gloss inline-flex items-baseline ${isSelected ? 'bg-blue-500/20 rounded' : ''}`}
          >
            <span
              onClick={() => onWordClick(ann.surface, para.text, ann)}
              className={`word-token cursor-pointer ${wordUnderline}`}
            >
              {ann.surface}
            </span>
            {ann.zh_short && (
              <span
                className={`ml-0.5 mr-0.5 text-[0.68em] font-sans font-normal select-none inline-flex items-center gap-0.5 ${inlineGlossColor}`}
              >
                <span
                  onClick={() => onWordClick(ann.surface, para.text, ann)}
                  className="cursor-pointer"
                >
                  ⁽{ann.zh_short}⁾
                </span>
                <button
                  type="button"
                  title="已掌握，不再提示"
                  onClick={(e) => {
                    e.stopPropagation();
                    onQuickMaster(ann.lemma, ann.zipf, para.text);
                  }}
                  className="opacity-0 group-hover/gloss:opacity-100 transition-opacity px-0.5 rounded hover:bg-emerald-500/20 hover:text-emerald-700 dark:hover:text-emerald-300 text-[10px] leading-none"
                >
                  ✓
                </button>
              </span>
            )}
          </span>
        );
      } else if (ann.display === 'highlight') {
        const cueBorder =
          ann.tier === 'phrase'
            ? theme === 'dark'
              ? 'border-b border-dotted border-[#a78bfa]/60'
              : theme === 'paper'
              ? 'border-b border-dotted border-[#8c6b9a]/55'
              : 'border-b border-dotted border-violet-500/55'
            : theme === 'dark'
            ? 'border-b border-dotted border-[#d4a359]/50'
            : theme === 'paper'
            ? 'border-b border-dotted border-[#a37d4f]/55'
            : 'border-b border-dotted border-amber-700/45';

        parts.push(
          <span
            key={`ann-${ann.start}`}
            onClick={() => onWordClick(ann.surface, para.text, ann)}
            onMouseEnter={(e) => onHoverWord(ann, e.currentTarget.getBoundingClientRect())}
            onMouseLeave={() => onHoverWord(null)}
            className={`word-token ${cueBorder} ${isSelected ? 'bg-blue-500/20' : ''}`}
          >
            {ann.surface}
          </span>
        );
      } else if (ann.display === 'underline') {
        const learnBorder =
          theme === 'dark'
            ? 'border-[#60a5fa]/60'
            : theme === 'paper'
            ? 'border-[#4a7c9b]/55'
            : 'border-sky-600/50';
        parts.push(
          <span
            key={`ann-${ann.start}`}
            onClick={() => onWordClick(ann.surface, para.text, ann)}
            onMouseEnter={(e) => onHoverWord(ann, e.currentTarget.getBoundingClientRect())}
            onMouseLeave={() => onHoverWord(null)}
            className={`word-token border-b border-dashed ${learnBorder} ${
              isSelected ? 'bg-blue-500/20' : ''
            }`}
          >
            {ann.surface}
          </span>
        );
      }

      cursor = ann.end;
    }

    if (cursor < para.text.length) {
      parts.push(
        <React.Fragment key={`seg-end-${cursor}`}>
          {renderPlainSegment(para.text.slice(cursor), `p-${para.id}-end`)}
        </React.Fragment>
      );
    }

    return (
      <div className="group relative" data-para-id={para.id}>
        {showChapter && (
          <h2 className={`text-xs font-sans font-semibold uppercase tracking-wider mb-3 mt-6 ${THEME_TOKENS[theme].muted}`}>
            {para.chapter_title}
          </h2>
        )}
        <div className="flex items-start gap-2">
          <p className="reading-prose flex-1" style={{ fontSize: `${fontSize}px` }}>
            {parts}
          </p>
          <div className="flex flex-col gap-1 pt-2 opacity-20 sm:opacity-0 group-hover:opacity-100 transition shrink-0">
            <button
              onClick={() => onToggleTranslate(para)}
              disabled={translating}
              className={`text-[11px] px-1.5 py-0.5 rounded border border-black/15 dark:border-white/15 hover:bg-amber-600 hover:text-white transition ${
                showTranslation ? 'bg-amber-600 text-white' : ''
              }`}
              title="点击显示/隐藏段落翻译"
            >
              {translating ? '...' : '译'}
            </button>
            <button
              onClick={() => onAnalyze(para)}
              className="text-[11px] px-1.5 py-0.5 rounded border border-black/15 dark:border-white/15 hover:bg-slate-800 hover:text-white transition"
              title="AI 句法拆解与逻辑分析"
            >
              析
            </button>
          </div>
        </div>

        {para.sentence_hints && para.sentence_hints.length > 0 && (
          <SentenceHintsBar hints={para.sentence_hints} theme={theme} />
        )}

        {showTranslation && translation && (
          <div
            className={`mt-2 pl-3 border-l-2 text-sm leading-relaxed ${
              theme === 'dark'
                ? 'border-amber-500/50 text-[#a5b0c4]'
                : theme === 'paper'
                ? 'border-[#b9834b]/60 text-[#5c4f41]'
                : 'border-amber-500/60 text-slate-600'
            }`}
          >
            {translation}
          </div>
        )}
      </div>
    );
  }
);

const SentenceHintsBar: React.FC<{
  hints: NonNullable<ParagraphItem['sentence_hints']>;
  theme: ReaderTheme;
}> = ({ hints, theme }) => {
  const [open, setOpen] = useState(false);
  const firstBackbone = hints.find((h) => h.backbone)?.backbone;
  return (
    <div className="mt-1.5">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className={`text-[11px] px-2 py-0.5 rounded-md border transition inline-flex items-center gap-1.5 max-w-full ${
          theme === 'dark'
            ? 'border-amber-500/30 text-amber-300/85 hover:bg-amber-500/10'
            : theme === 'paper'
            ? 'border-[#b9834b]/35 text-[#8a5d2e] hover:bg-[#b9834b]/10'
            : 'border-amber-500/30 text-amber-700 hover:bg-amber-50'
        }`}
      >
        <span className="shrink-0 font-medium">
          {open ? '收起主干与意群' : `主干与意群 (${hints.length})`}
        </span>
        {!open && firstBackbone && (
          <span className="truncate opacity-75">· {firstBackbone}</span>
        )}
      </button>
      {open && (
        <div
          className={`mt-1.5 p-2.5 rounded-lg border text-xs space-y-2 ${
            theme === 'dark'
              ? 'bg-white/5 border-white/10 text-slate-300'
              : theme === 'paper'
              ? 'bg-[#efe6d5]/70 border-[#d6c7b2] text-[#4a3f35]'
              : 'bg-amber-50/60 border-amber-200/70 text-slate-700'
          }`}
        >
          {hints.map((h, idx) => (
            <div key={idx} className="space-y-1">
              {h.backbone && (
                <div className="font-medium">
                  <span className="opacity-65 mr-1">主干:</span>
                  {h.backbone}
                </div>
              )}
              {h.chunks && h.chunks.length > 0 && (
                <div className="leading-relaxed opacity-90">
                  <span className="opacity-65 mr-1">意群节奏:</span>
                  {h.chunks.map((c, ci) => (
                    <React.Fragment key={ci}>
                      <span
                        className={`px-1 py-0.5 rounded ${
                          theme === 'dark' ? 'bg-white/10' : 'bg-black/5'
                        }`}
                      >
                        {c}
                      </span>
                      {ci < h.chunks.length - 1 && (
                        <span className="mx-1.5 text-amber-600/70 font-bold">│</span>
                      )}
                    </React.Fragment>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export const ReaderView: React.FC<ReaderViewProps> = ({
  docId,
  profile,
  appInfo,
  onRefreshAppInfo,
  onProfileChange,
  onBack,
}) => {
  const [data, setData] = useState<DocumentReaderResponse | null>(null);
  const [toc, setToc] = useState<TocItem[]>([]);
  const [showToc, setShowToc] = useState(false);
  const [models, setModels] = useState<LLMProfileInfo[]>([]);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [theme, setTheme] = useState<ReaderTheme>('paper');
  const [fontSize, setFontSize] = useState(18);
  const [showPrefs, setShowPrefs] = useState(false);
  const [draftVocab, setDraftVocab] = useState(profile.vocab_size);
  const [draftDensity, setDraftDensity] = useState(profile.annotation_density);
  const sliderTimerRef = useRef<number | null>(null);

  // Behavioral signals: 350ms hover whisper tooltip + WPM reading speed tracking
  const [whisperTip, setWhisperTip] = useState<{
    word: string;
    meaning: string;
    x: number;
    y: number;
  } | null>(null);
  const hoverTimerRef = useRef<number | null>(null);
  const pageStartRef = useRef<number>(Date.now());
  const [lastWpm, setLastWpm] = useState<number | null>(null);
  const touchStartRef = useRef<{ x: number; y: number } | null>(null);

  useEffect(() => {
    setDraftVocab(profile.vocab_size);
    setDraftDensity(profile.annotation_density);
  }, [profile.vocab_size, profile.annotation_density]);

  // Word inspector state
  const [selectedWord, setSelectedWord] = useState<WordDetail | null>(null);
  const [selectedSentence, setSelectedSentence] = useState('');
  const [wordLoading, setWordLoading] = useState(false);
  const [wordAI, setWordAI] = useState<WordContextAI | null>(null);
  const [wordAILoading, setWordAILoading] = useState(false);

  // Paragraph on-demand translation & AI analysis
  const [translations, setTranslations] = useState<Record<number, string>>({});
  const [visibleTranslations, setVisibleTranslations] = useState<Record<number, boolean>>({});
  const [translatingIds, setTranslatingIds] = useState<Record<number, boolean>>({});
  const [pageTranslating, setPageTranslating] = useState(false);

  const [paraAnalysis, setParaAnalysis] = useState<ParagraphAnalysisAI | null>(null);
  const [paraAnalyzing, setParaAnalyzing] = useState(false);
  const [aiError, setAiError] = useState('');

  // Text selection floating toolbar (划词翻译 / 收藏短语)
  const [selectionBox, setSelectionBox] = useState<{
    text: string;
    context: string;
    x: number;
    y: number;
  } | null>(null);
  const [selectionResult, setSelectionResult] = useState<{
    text: string;
    translation?: string;
    meaning?: string;
    explanation?: string;
    saved?: boolean;
  } | null>(null);
  const [selectionLoading, setSelectionLoading] = useState(false);
  const [pulseNotice, setPulseNotice] = useState('');
  const prefetchedSemIdsRef = useRef<Set<number>>(new Set());

  const loadReader = useCallback(
    async (pageOffset: number, triggerAutoGloss = true) => {
      setLoading(true);
      try {
        const res = await api.getDocumentReader(docId, pageOffset, PAGE_SIZE);
        setData(res);
        pageStartRef.current = Date.now();

        if (triggerAutoGloss) {
          const missingMap = new Map<string, string>();
          for (const p of res.paragraphs) {
            for (const ann of p.annotations) {
              if (ann.display === 'ruby' && !ann.zh_short && !missingMap.has(ann.lemma)) {
                missingMap.set(ann.lemma, p.text);
              }
            }
          }
          if (missingMap.size > 0) {
            const batch = Array.from(missingMap.entries())
              .slice(0, 20)
              .map(([lemma, context]) => ({ lemma, context }));
            api.batchGloss(batch).then((g) => {
              if (g.updated && Object.keys(g.updated).length > 0) {
                api.getDocumentReader(docId, pageOffset, PAGE_SIZE).then(setData);
              }
            }).catch(() => {});
          }

          if (profile.reading_mode !== 'original') {
            const semTargets = res.paragraphs
              .slice(0, 5)
              .filter((p) => p.word_count >= 12 && (!p.sentence_hints || p.sentence_hints.length === 0))
              .map((p) => ({ paragraph_id: p.id, text: p.text }));
            if (semTargets.length > 0) {
              api.prefetchParagraphSemantics(semTargets, res.document.domain)
                .then((r) => {
                  if (r.processed > 0) {
                    api.getDocumentReader(docId, pageOffset, PAGE_SIZE).then(setData);
                  }
                })
                .catch(() => {});
            }
          }
        }
        if (profile.auto_syntax && res.paragraphs.length > 0) {
          const firstP = res.paragraphs[0];
          api.paragraphAnalyze(firstP.id, firstP.text, res.document.domain)
            .then(setParaAnalysis)
            .catch(() => {});
        }
      } finally {
        setLoading(false);
      }
    },
    [docId, profile.auto_syntax, profile.reading_mode]
  );

  useEffect(() => {
    api.getDocumentToc(docId).then(setToc).catch(() => {});
    api.listModels().then(setModels).catch(() => {});
  }, [docId]);

  useEffect(() => {
    loadReader(offset, true);
  }, [loadReader, offset]);

  // Viewport-based incremental semantic prefetch when scrolling long pages
  useEffect(() => {
    if (!data || profile.reading_mode === 'original') return;
    const paraMap = new Map(data.paragraphs.map((p) => [p.id, p]));
    let timer: number | null = null;
    const pendingQueue = new Set<number>();

    const flushQueue = () => {
      if (pendingQueue.size === 0) return;
      const batchIds = Array.from(pendingQueue).slice(0, 4);
      pendingQueue.clear();
      const targets = batchIds
        .map((id) => paraMap.get(id))
        .filter((p): p is ParagraphItem => Boolean(p && p.word_count >= 12))
        .map((p) => ({ paragraph_id: p.id, text: p.text }));
      if (targets.length === 0) return;
      targets.forEach((t) => prefetchedSemIdsRef.current.add(t.paragraph_id));
      api.prefetchParagraphSemantics(targets, data.document.domain)
        .then((r) => {
          if (r.processed > 0) {
            api.getDocumentReader(docId, offset, PAGE_SIZE).then(setData).catch(() => {});
          }
        })
        .catch(() => {});
    };

    const observer = new IntersectionObserver(
      (entries) => {
        let added = false;
        for (const entry of entries) {
          if (!entry.isIntersecting) continue;
          const idAttr = (entry.target as HTMLElement).dataset.paraId;
          const pid = idAttr ? Number(idAttr) : 0;
          const para = paraMap.get(pid);
          if (
            pid &&
            para &&
            para.word_count >= 12 &&
            !prefetchedSemIdsRef.current.has(pid) &&
            (!para.sentence_hints || para.sentence_hints.length === 0)
          ) {
            pendingQueue.add(pid);
            added = true;
          }
        }
        if (added) {
          if (timer) window.clearTimeout(timer);
          timer = window.setTimeout(flushQueue, 250);
        }
      },
      { rootMargin: '400px 0px' }
    );

    const nodes = document.querySelectorAll('[data-para-id]');
    nodes.forEach((n) => observer.observe(n));

    return () => {
      observer.disconnect();
      if (timer) window.clearTimeout(timer);
    };
  }, [data, docId, offset, profile.reading_mode]);

  const handleVocabChange = (newVocab: number) => {
    setDraftVocab(newVocab);
    if (sliderTimerRef.current) window.clearTimeout(sliderTimerRef.current);
    sliderTimerRef.current = window.setTimeout(async () => {
      const updated = await api.updateProfile({ vocab_size: newVocab });
      onProfileChange(updated);
      loadReader(offset, true);
    }, 280);
  };

  const handleModeChange = async (mode: UserProfile['reading_mode']) => {
    const updated = await api.updateProfile({ reading_mode: mode });
    onProfileChange(updated);
    loadReader(offset, false);
  };

  const handleModelChange = async (key: string) => {
    const updated = await api.updateProfile({ active_llm_profile: key });
    onProfileChange(updated);
  };

  const CEFR_VOCAB_MAP: Record<UserProfile['cefr_level'], number> = {
    A1: 1000,
    A2: 2000,
    B1: 4500,
    B2: 7500,
    C1: 11000,
    C2: 15000,
  };

  const handleCefrChange = async (cefr: UserProfile['cefr_level']) => {
    const updated = await api.updateProfile({
      cefr_level: cefr,
      vocab_size: CEFR_VOCAB_MAP[cefr],
    });
    onProfileChange(updated);
    loadReader(offset, true);
  };

  const handleDensityChange = (density: number) => {
    setDraftDensity(density);
    if (sliderTimerRef.current) window.clearTimeout(sliderTimerRef.current);
    sliderTimerRef.current = window.setTimeout(async () => {
      const updated = await api.updateProfile({ annotation_density: density });
      onProfileChange(updated);
      loadReader(offset, false);
    }, 280);
  };

  const handleAutoSyntaxToggle = async (enabled: boolean) => {
    const updated = await api.updateProfile({ auto_syntax: enabled });
    onProfileChange(updated);
  };

  const handleHoverWord = useCallback((ann: WordAnnotation | null, rect?: DOMRect) => {
    if (hoverTimerRef.current) {
      window.clearTimeout(hoverTimerRef.current);
      hoverTimerRef.current = null;
    }
    if (!ann || !rect || !ann.zh_short) {
      setWhisperTip(null);
      return;
    }
    hoverTimerRef.current = window.setTimeout(() => {
      setWhisperTip({
        word: ann.surface,
        meaning: ann.zh_short,
        x: rect.left + rect.width / 2,
        y: Math.max(56, rect.top - 6),
      });
    }, 350);
  }, []);

  const handleWordClick = useCallback(async (word: string, paragraphText: string, ann?: WordAnnotation) => {
    setSelectedSentence(paragraphText);
    setWordAI(null);
    setParaAnalysis(null);
    setSelectionResult(null);
    setAiError('');

    if (!ann || ann.display === 'none') {
      api.submitPredictionFeedback({
        event_type: 'false_negative',
        lemma: word,
        document_id: docId,
      }).catch(() => {});
    }

    // Instant 0ms optimistic preview if word annotation is already on the page
    if (ann) {
      setSelectedWord({
        surface: word,
        lemma: ann.lemma,
        zipf: ann.zipf,
        phonetic: ann.phonetic || '',
        pos: '',
        zh_short: ann.zh_short || '',
        zh_detail: '',
        cefr: ann.cefr || '',
        mastery: ann.mastery ?? 2,
        lookup_count: 1,
        custom_meaning: '',
        note: '',
      });
      setWordLoading(false);
    } else {
      setWordLoading(true);
    }

    try {
      const detail = await api.lookupWord(word);
      setSelectedWord(detail);
    } finally {
      setWordLoading(false);
    }
  }, []);

  const handleWordContextAI = async () => {
    if (!selectedWord) return;
    setWordAILoading(true);
    setAiError('');
    try {
      const res = await api.wordContextAI(selectedWord.surface, selectedSentence);
      setWordAI(res);
      onRefreshAppInfo?.();
    } catch (e: unknown) {
      setAiError(e instanceof Error ? e.message : 'AI 请求失败');
    } finally {
      setWordAILoading(false);
    }
  };

  const handleMarkMastery = useCallback(
    async (mastery: number) => {
      if (!selectedWord) return;
      const targetLemma = selectedWord.lemma;
      const fallbackMeaning = selectedWord.custom_meaning || selectedWord.zh_short || '';
      setSelectedWord((prev) => (prev ? { ...prev, mastery } : null));

      // Optimistic 0ms UI update in local paragraphs without reloading the whole page
      setData((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          paragraphs: prev.paragraphs.map((p) => {
            if (mastery >= 3) {
              return {
                ...p,
                annotations: p.annotations.filter((a) => a.lemma !== targetLemma),
              };
            }
            return {
              ...p,
              annotations: p.annotations.map((a) => {
                if (a.lemma !== targetLemma) return a;
                return {
                  ...a,
                  mastery,
                  display: mastery === 2 ? 'underline' : 'ruby',
                  tier: mastery === 2 ? 'learning' : 'hard',
                  zh_short: a.zh_short || fallbackMeaning,
                };
              }),
            };
          }),
        };
      });

      if (mastery >= 3) {
        api.submitPredictionFeedback({
          event_type: 'false_positive',
          lemma: targetLemma,
          document_id: docId,
          zipf: selectedWord.zipf,
        }).catch(() => {});
      }

      api.updateWordMastery(targetLemma, mastery, {
        example_sentence: selectedSentence.slice(0, 300),
      }).catch(() => {});
    },
    [selectedWord, selectedSentence, docId]
  );

  const handleQuickMaster = useCallback(
    (lemma: string, zipf: number, sentence: string) => {
      setData((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          paragraphs: prev.paragraphs.map((p) => ({
            ...p,
            annotations: p.annotations.filter((a) => a.lemma !== lemma),
          })),
        };
      });
      api.submitPredictionFeedback({
        event_type: 'false_positive',
        lemma,
        document_id: docId,
        zipf,
      }).catch(() => {});
      api.updateWordMastery(lemma, 4, {
        example_sentence: sentence.slice(0, 300),
      }).catch(() => {});
    },
    [docId]
  );

  const handleToggleParaTranslate = async (para: ParagraphItem) => {
    if (visibleTranslations[para.id]) {
      setVisibleTranslations((prev) => ({ ...prev, [para.id]: false }));
      return;
    }
    if (translations[para.id]) {
      setVisibleTranslations((prev) => ({ ...prev, [para.id]: true }));
      return;
    }
    setTranslatingIds((prev) => ({ ...prev, [para.id]: true }));
    setAiError('');
    try {
      const res = await api.paragraphTranslate(para.id, para.text, data?.document.domain || 'general');
      setTranslations((prev) => ({ ...prev, [para.id]: res.translation }));
      setVisibleTranslations((prev) => ({ ...prev, [para.id]: true }));
    } catch (e: unknown) {
      setAiError(e instanceof Error ? e.message : '段落翻译失败，请检查模型连接');
    } finally {
      setTranslatingIds((prev) => ({ ...prev, [para.id]: false }));
    }
  };

  const handleTranslatePage = async () => {
    if (!data) return;
    const allVisible = data.paragraphs.every((p) => visibleTranslations[p.id]);
    if (allVisible) {
      const next: Record<number, boolean> = { ...visibleTranslations };
      data.paragraphs.forEach((p) => {
        next[p.id] = false;
      });
      setVisibleTranslations(next);
      return;
    }
    setPageTranslating(true);
    setAiError('');
    try {
      for (const p of data.paragraphs) {
        if (!translations[p.id]) {
          const res = await api.paragraphTranslate(p.id, p.text, data.document.domain);
          setTranslations((prev) => ({ ...prev, [p.id]: res.translation }));
        }
        setVisibleTranslations((prev) => ({ ...prev, [p.id]: true }));
      }
    } catch (e: unknown) {
      setAiError(e instanceof Error ? e.message : '整页翻译中断');
    } finally {
      setPageTranslating(false);
    }
  };

  const handleAnalyzeParagraph = async (para: ParagraphItem) => {
    setSelectedWord(null);
    setSelectionResult(null);
    setParaAnalyzing(true);
    setParaAnalysis(null);
    setAiError('');
    try {
      const res = await api.paragraphAnalyze(para.id, para.text, data?.document.domain || 'general');
      setParaAnalysis(res);
    } catch (e: unknown) {
      setAiError(e instanceof Error ? e.message : '段落分析失败');
    } finally {
      setParaAnalyzing(false);
    }
  };

  const handleTextMouseUp = () => {
    const sel = window.getSelection();
    if (!sel || sel.isCollapsed) {
      setSelectionBox(null);
      return;
    }
    const text = sel.toString().trim();
    if (text.length < 3 || !text.includes(' ')) {
      // Single word clicks are handled by onClick
      setSelectionBox(null);
      return;
    }
    const range = sel.getRangeAt(0);
    const rect = range.getBoundingClientRect();
    const anchorText = sel.anchorNode?.parentElement?.closest('p')?.textContent || text;
    setSelectionBox({
      text,
      context: anchorText.slice(0, 400),
      x: rect.left + rect.width / 2,
      y: Math.max(60, rect.top - 10),
    });
  };

  const handleSelectionAction = async (action: 'translate' | 'phrase' | 'save') => {
    if (!selectionBox) return;
    const { text, context } = selectionBox;
    setSelectionBox(null);
    setSelectedWord(null);
    setParaAnalysis(null);
    setAiError('');

    if (action === 'save') {
      await api.updateWordMastery(text, 2, { example_sentence: context });
      setSelectionResult({ text, saved: true });
      return;
    }

    setSelectionLoading(true);
    setSelectionResult({ text });
    try {
      const res = await api.selectionAI(text, context, action);
      setSelectionResult({
        text,
        translation: res.translation,
        meaning: res.meaning,
        explanation: res.explanation,
      });
    } catch (e: unknown) {
      setAiError(e instanceof Error ? e.message : '划词 AI 请求失败');
    } finally {
      setSelectionLoading(false);
    }
  };

  // Keyboard shortcuts: 1 = Mastered, 2 = Learning, 3 = Unknown
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (!selectedWord) return;
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.key === '1') handleMarkMastery(4);
      if (e.key === '2') handleMarkMastery(2);
      if (e.key === '3') handleMarkMastery(0);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [selectedWord, handleMarkMastery]);

  const t = THEME_TOKENS[theme];
  const themeClasses = t.page;
  const headerClasses = t.header;

  const goPrevPage = useCallback(() => {
    if (offset === 0) return;
    const next = Math.max(0, offset - PAGE_SIZE);
    setOffset(next);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }, [offset]);

  const goNextPage = useCallback(() => {
    if (!data || offset + PAGE_SIZE >= data.total_paragraphs) return;
    const mins = (Date.now() - pageStartRef.current) / 60000;
    const pageWords = data.paragraphs.reduce((acc, p) => acc + p.word_count, 0);
    if (mins > 0.15 && pageWords > 30) {
      const wpm = Math.max(40, Math.min(500, Math.round(pageWords / mins)));
      setLastWpm(wpm);
      if (wpm > 240 && profile.vocab_size < 15000) {
        api.updateProfile({ vocab_size: profile.vocab_size + 500 }).then(onProfileChange);
      } else if (wpm < 90 && profile.vocab_size > 2000) {
        api.updateProfile({ vocab_size: profile.vocab_size - 500 }).then(onProfileChange);
      }
    }
    const next = offset + PAGE_SIZE;
    setOffset(next);
    api.updateProgress(docId, next);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }, [data, offset, docId, profile.vocab_size, onProfileChange]);

  const handleTouchStart = (e: React.TouchEvent) => {
    if (e.touches.length !== 1) return;
    touchStartRef.current = { x: e.touches[0].clientX, y: e.touches[0].clientY };
  };

  const handleTouchEnd = (e: React.TouchEvent) => {
    if (!touchStartRef.current || e.changedTouches.length !== 1) return;
    const sel = window.getSelection();
    if (sel && !sel.isCollapsed) return; // Don't flip page while selecting text
    const dx = e.changedTouches[0].clientX - touchStartRef.current.x;
    const dy = e.changedTouches[0].clientY - touchStartRef.current.y;
    touchStartRef.current = null;
    if (Math.abs(dx) > 85 && Math.abs(dy) < 50) {
      if (dx < 0) goNextPage();
      else goPrevPage();
    }
  };

  let lastChapter = '';
  const progressPct = data
    ? Math.min(100, Math.round(((offset + data.paragraphs.length) / Math.max(1, data.total_paragraphs)) * 100))
    : 0;

  return (
    <div className={`min-h-screen pb-16 md:pb-0 transition-colors duration-200 ${themeClasses}`}>
      {/* Top Toolbar */}
      <header className={`sticky top-0 z-20 border-b backdrop-blur ${headerClasses}`}>
        <div className="max-w-7xl mx-auto px-4 h-14 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2 min-w-0">
            <button
              onClick={onBack}
              className="p-1.5 rounded-lg hover:bg-black/5 dark:hover:bg-white/10 transition"
              title="返回书库"
            >
              <ArrowLeft className="w-4 h-4" />
            </button>
            <button
              onClick={() => setShowToc(!showToc)}
              className={`p-1.5 rounded-lg transition ${
                showToc ? 'bg-amber-600 text-white' : 'hover:bg-black/5 dark:hover:bg-white/10'
              }`}
              title="目录 (TOC)"
            >
              <List className="w-4 h-4" />
            </button>
            <h1 className="text-sm font-medium truncate max-w-[180px] md:max-w-xs">
              {data?.document.title || '加载中...'}
            </h1>
            <span className="hidden md:inline text-[11px] opacity-50">{progressPct}%</span>
          </div>

          <div className="flex items-center gap-2 md:gap-4">
            {/* Vocab slider */}
            <div className="hidden lg:flex items-center gap-2 text-xs">
              <span className="opacity-65">词汇量</span>
              <input
                type="range"
                min={2000}
                max={15000}
                step={500}
                value={draftVocab}
                onChange={(e) => handleVocabChange(Number(e.target.value))}
                className="w-20 accent-amber-600 cursor-pointer"
              />
              <span className="font-mono font-medium w-9">
                {(draftVocab / 1000).toFixed(1)}k
              </span>
            </div>

            {/* Reading Mode */}
            <div className="flex rounded-lg border border-black/10 dark:border-white/10 p-0.5 text-xs">
              {(['original', 'adaptive', 'intensive'] as const).map((m) => (
                <button
                  key={m}
                  onClick={() => handleModeChange(m)}
                  className={`px-2 py-1 rounded-md transition ${
                    profile.reading_mode === m
                      ? 'bg-amber-600 text-white font-medium'
                      : 'opacity-70 hover:opacity-100'
                  }`}
                >
                  {m === 'original' ? '纯净' : m === 'adaptive' ? '伴读' : '精读'}
                </button>
              ))}
            </div>

            {/* Page Translation Toggle */}
            <button
              onClick={handleTranslatePage}
              disabled={pageTranslating}
              className="hidden sm:flex items-center gap-1 px-2.5 py-1 rounded-lg border border-black/10 dark:border-white/10 text-xs hover:bg-black/5 dark:hover:bg-white/10 disabled:opacity-50"
              title="按需翻译本页段落（点击才显示）"
            >
              <Languages className="w-3.5 h-3.5" />
              {pageTranslating ? '翻译中...' : '本页译文'}
            </button>

            {/* Model selector (desktop only, hidden in web_trial) */}
            {appInfo?.app_mode !== 'web_trial' && models.length > 0 && (
              <select
                value={profile.active_llm_profile}
                onChange={(e) => handleModelChange(e.target.value)}
                className="hidden md:block text-xs border border-black/10 dark:border-white/10 rounded-lg px-2 py-1 bg-transparent"
                title="切换本地/云端 AI 模型"
              >
                {models.map((m) => (
                  <option key={m.key} value={m.key} className="text-slate-900">
                    {m.label}
                  </option>
                ))}
              </select>
            )}

            {/* Font size, Prefs & Theme */}
            <div className="relative flex items-center gap-1 text-xs">
              <button
                onClick={() => setShowPrefs(!showPrefs)}
                className={`flex items-center gap-1 px-2 py-1 rounded-lg border transition ${
                  showPrefs
                    ? 'bg-amber-600 text-white border-amber-600'
                    : 'border-black/10 dark:border-white/10 hover:bg-black/5 dark:hover:bg-white/10'
                }`}
                title="语言程度、词汇量与句型拆解设置"
              >
                <SlidersHorizontal className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">{profile.cefr_level}</span>
              </button>

              {showPrefs && (
                <div className="absolute right-0 top-11 w-72 rounded-2xl border border-slate-200 bg-white text-slate-800 shadow-xl p-4 space-y-3 z-50">
                  <div className="font-semibold text-xs text-slate-900">学习与难度偏好</div>
                  <div>
                    <label className="block text-[11px] text-slate-500 mb-1">当前英语程度 (CEFR)</label>
                    <div className="grid grid-cols-6 gap-1">
                      {(['A1', 'A2', 'B1', 'B2', 'C1', 'C2'] as const).map((lvl) => (
                        <button
                          key={lvl}
                          onClick={() => handleCefrChange(lvl)}
                          className={`py-1 rounded-lg text-[11px] font-medium border ${
                            profile.cefr_level === lvl
                              ? 'bg-amber-600 text-white border-amber-600'
                              : 'border-slate-200 hover:bg-slate-50'
                          }`}
                        >
                          {lvl}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div>
                    <div className="flex justify-between text-[11px] text-slate-500 mb-1">
                      <span>词汇量阈值</span>
                      <span className="font-mono font-medium text-slate-800">
                        {draftVocab.toLocaleString()}
                      </span>
                    </div>
                    <input
                      type="range"
                      min={1000}
                      max={20000}
                      step={500}
                      value={draftVocab}
                      onChange={(e) => handleVocabChange(Number(e.target.value))}
                      className="w-full accent-amber-600"
                    />
                  </div>

                  <div>
                    <div className="flex justify-between text-[11px] text-slate-500 mb-1">
                      <span>自动注释密度上限</span>
                      <span className="font-mono font-medium text-slate-800">
                        {Math.round(draftDensity * 100)}%
                      </span>
                    </div>
                    <input
                      type="range"
                      min={0.03}
                      max={0.22}
                      step={0.01}
                      value={draftDensity}
                      onChange={(e) => handleDensityChange(Number(e.target.value))}
                      className="w-full accent-amber-600"
                    />
                  </div>

                  <label className="flex items-center justify-between pt-1 border-t border-slate-100 cursor-pointer">
                    <span className="text-[11px] text-slate-700">默认自动句型拆解</span>
                    <input
                      type="checkbox"
                      checked={Boolean(profile.auto_syntax)}
                      onChange={(e) => handleAutoSyntaxToggle(e.target.checked)}
                      className="accent-amber-600 w-4 h-4"
                    />
                  </label>
                </div>
              )}

              <button
                onClick={() => setFontSize((s) => Math.max(15, s - 1))}
                className="px-1.5 py-1 rounded hover:bg-black/5 dark:hover:bg-white/10"
                title="缩小字号"
              >
                A-
              </button>
              <button
                onClick={() => setFontSize((s) => Math.min(23, s + 1))}
                className="px-1.5 py-1 rounded hover:bg-black/5 dark:hover:bg-white/10"
                title="放大字号"
              >
                A+
              </button>
              <button
                onClick={() => setTheme(theme === 'paper' ? 'light' : theme === 'light' ? 'dark' : 'paper')}
                className="p-1.5 rounded-lg hover:bg-black/5 dark:hover:bg-white/10 transition"
                title="切换主题"
              >
                {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
              </button>
            </div>
          </div>
        </div>
      </header>

      <div className="max-w-7xl mx-auto px-4 py-8 grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Optional Left TOC Drawer */}
        {showToc && (
          <aside className="lg:col-span-3">
            <div
              className={`lg:sticky lg:top-20 rounded-2xl border p-4 max-h-[75vh] overflow-y-auto ${
                theme === 'dark'
                  ? 'bg-[#1e222a] border-slate-800'
                  : 'bg-white/85 border-black/10 shadow-xs'
              }`}
            >
              <h3 className="text-xs font-semibold uppercase tracking-wider opacity-60 mb-3">
                目录 ({toc.length})
              </h3>
              {toc.length === 0 ? (
                <p className="text-xs opacity-50">本文暂无章节标题</p>
              ) : (
                <ul className="space-y-1 text-xs">
                  {toc.map((item, idx) => {
                    const targetPageOffset = Math.floor(item.start_index / PAGE_SIZE) * PAGE_SIZE;
                    const active = offset === targetPageOffset;
                    return (
                      <li
                        key={idx}
                        onClick={() => {
                          setOffset(targetPageOffset);
                          window.scrollTo({ top: 0, behavior: 'smooth' });
                        }}
                        className={`px-2.5 py-1.5 rounded-lg cursor-pointer truncate transition ${
                          active
                            ? 'bg-amber-600 text-white font-medium'
                            : 'hover:bg-black/5 dark:hover:bg-white/10 opacity-80'
                        }`}
                        title={item.chapter_title}
                      >
                        {item.chapter_title}
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          </aside>
        )}

        {/* Center Reading Area */}
        <main
          className={showToc ? 'lg:col-span-5' : 'lg:col-span-8'}
          onMouseUp={handleTextMouseUp}
          onTouchStart={handleTouchStart}
          onTouchEnd={handleTouchEnd}
        >
          <div className="max-w-[68ch] mx-auto">
            {loading && !data ? (
              <div className="py-20 text-center opacity-50 text-sm">正在解析段落...</div>
            ) : (
              <div className="space-y-6">
                {data?.paragraphs.map((p) => {
                  const showChapter = Boolean(p.chapter_title && p.chapter_title !== lastChapter);
                  if (p.chapter_title) lastChapter = p.chapter_title;
                  return (
                    <ParagraphBlock
                      key={p.id}
                      para={p}
                      showChapter={showChapter}
                      fontSize={fontSize}
                      theme={theme}
                      selectedLemma={selectedWord?.lemma}
                      translation={translations[p.id]}
                      showTranslation={Boolean(visibleTranslations[p.id])}
                      translating={Boolean(translatingIds[p.id])}
                      onWordClick={handleWordClick}
                      onQuickMaster={handleQuickMaster}
                      onHoverWord={handleHoverWord}
                      onToggleTranslate={handleToggleParaTranslate}
                      onAnalyze={handleAnalyzeParagraph}
                    />
                  );
                })}
              </div>
            )}

            {/* Pagination */}
            {data && (
              <div className={`mt-12 pt-6 border-t flex items-center justify-between text-xs ${t.border}`}>
                <button
                  disabled={offset === 0}
                  onClick={goPrevPage}
                  className={`flex items-center gap-1 px-3 py-1.5 rounded-lg border disabled:opacity-35 ${t.border}`}
                >
                  <ChevronLeft className="w-4 h-4" /> 上一页
                </button>
                <span className={t.muted}>
                  段落 {offset + 1}–{Math.min(offset + PAGE_SIZE, data.total_paragraphs)} /{' '}
                  {data.total_paragraphs}
                  {lastWpm ? ` · ${lastWpm} WPM` : ''}
                </span>
                <button
                  disabled={offset + PAGE_SIZE >= data.total_paragraphs}
                  onClick={goNextPage}
                  className={`flex items-center gap-1 px-3 py-1.5 rounded-lg border disabled:opacity-35 ${t.border}`}
                >
                  下一页 <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            )}

            {data && (
              <div className={`mt-4 flex flex-wrap items-center justify-center gap-2 text-[11px] ${t.muted}`}>
                <span>本页辅助体验：</span>
                {(
                  [
                    ['pulse_too_many', '提示太多', '已降低提示密度，减少干扰'],
                    ['pulse_just_right', '刚刚好', '已记录当前舒适节奏'],
                    ['pulse_too_hard', '有点吃力', '已提高辅助密度与核心提示'],
                  ] as const
                ).map(([evt, label, msg]) => (
                  <button
                    key={evt}
                    onClick={() => {
                      setPulseNotice('调整中...');
                      api.submitPredictionFeedback({ event_type: evt, document_id: docId })
                        .then(() => api.getProfile())
                        .then((updated) => {
                          onProfileChange(updated);
                          setPulseNotice(`${msg}（当前密度 ${Math.round(updated.annotation_density * 100)}%）`);
                          loadReader(offset, false);
                        })
                        .catch(() => setPulseNotice('反馈提交失败，请检查后端连接'));
                    }}
                    className={`px-2.5 py-1 rounded-full border transition hover:bg-amber-600/15 ${t.border}`}
                  >
                    {label}
                  </button>
                ))}
                {pulseNotice && (
                  <span className="ml-1 text-amber-600 dark:text-amber-400 font-medium">
                    {pulseNotice}
                  </span>
                )}
              </div>
            )}
          </div>
        </main>

        {/* Right Word & AI Inspector (Desktop sidebar + Mobile Bottom Sheet Drawer) */}
        <aside
          className={`${
            selectedWord || paraAnalysis || paraAnalyzing || selectionResult || selectionLoading
              ? 'fixed inset-x-0 bottom-0 z-40 lg:static lg:col-span-4'
              : 'hidden lg:block lg:col-span-4'
          }`}
        >
          <div
            className={`lg:sticky lg:top-20 rounded-t-2xl lg:rounded-2xl border p-5 space-y-4 max-h-[68vh] lg:max-h-[82vh] overflow-y-auto shadow-2xl lg:shadow-xs ${t.card}`}
          >
            {(selectedWord || paraAnalysis || selectionResult) && (
              <div className="flex justify-end lg:hidden -mb-2">
                <button
                  onClick={() => {
                    setSelectedWord(null);
                    setParaAnalysis(null);
                    setSelectionResult(null);
                  }}
                  className="p-1 rounded-lg bg-black/5 dark:bg-white/10"
                  title="关闭卡片"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            )}
            {aiError && (
              <div className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-lg px-3 py-2 space-y-1.5">
                <p>{aiError}</p>
                {appInfo?.app_mode === 'web_trial' && aiError.includes('试用') && (
                  <a
                    href={appInfo.desktop_download_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-block px-2.5 py-1 rounded-md bg-amber-600 text-white font-medium"
                  >
                    立即下载桌面版
                  </a>
                )}
              </div>
            )}

            {selectionLoading ? (
              <div className="py-10 text-center text-xs opacity-60">正在解析选中片段...</div>
            ) : selectionResult ? (
              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-sm flex items-center gap-1.5">
                    <Languages className="w-4 h-4 text-amber-600" /> 划词解析
                  </span>
                  <button
                    onClick={() => handleSelectionAction('save')}
                    className="px-2 py-1 rounded-lg bg-amber-600 text-white text-[11px]"
                  >
                    存为短语
                  </button>
                </div>
                <p className="p-2.5 rounded-xl bg-black/5 dark:bg-white/5 italic leading-relaxed">
                  “{selectionResult.text}”
                </p>
                {selectionResult.saved && (
                  <p className="text-emerald-600 font-medium">已保存到个人短语库（学习中）！</p>
                )}
                {selectionResult.translation && (
                  <div className="space-y-1">
                    <div className="font-semibold opacity-70">中文译文</div>
                    <p className="text-sm leading-relaxed">{selectionResult.translation}</p>
                  </div>
                )}
                {selectionResult.meaning && (
                  <div className="space-y-1">
                    <div className="font-semibold text-amber-700 dark:text-amber-300">
                      短语释义：{selectionResult.meaning}
                    </div>
                    <p className="leading-relaxed opacity-85">{selectionResult.explanation}</p>
                  </div>
                )}
              </div>
            ) : paraAnalyzing ? (
              <div className="py-10 text-center text-xs opacity-60">正在调用 AI 分析段落结构与专业概念...</div>
            ) : paraAnalysis ? (
              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-sm flex items-center gap-1.5">
                    <Sparkles className="w-4 h-4 text-amber-600" /> 段落深度研读
                  </span>
                  {paraAnalysis._model && (
                    <span className="opacity-50 text-[10px]">{paraAnalysis._model}</span>
                  )}
                </div>
                <div className="p-3 rounded-xl bg-amber-500/10 space-y-1">
                  <div className="font-semibold text-amber-800 dark:text-amber-300">核心观点</div>
                  <p className="leading-relaxed opacity-90">{paraAnalysis.core_point}</p>
                </div>
                <div className="space-y-1">
                  <div className="font-semibold opacity-75">长难句主干拆解</div>
                  <p className="italic opacity-65 text-[11px]">{paraAnalysis.hard_sentence}</p>
                  <p className="leading-relaxed">{paraAnalysis.syntax_breakdown}</p>
                </div>
                {paraAnalysis.domain_concepts?.length > 0 && (
                  <div className="space-y-1.5 pt-1 border-t border-black/10 dark:border-white/10">
                    <div className="font-semibold opacity-75">专业概念</div>
                    {paraAnalysis.domain_concepts.map((c, idx) => (
                      <div key={idx} className="leading-relaxed">
                        <span className="font-semibold">{c.term}：</span>
                        <span className="opacity-85">{c.explanation}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : !selectedWord ? (
              <div className="py-10 text-center space-y-2">
                <BookOpenCheck className={`w-7 h-7 mx-auto ${t.muted}`} />
                <p className="text-sm font-medium">点击单词查词 · 点击「译 / 析」看段解</p>
                <p className={`text-xs ${t.muted}`}>
                  快捷键：<kbd className={`px-1.5 py-0.5 rounded ${t.kbd}`}>1</kbd> 标熟 ·{' '}
                  <kbd className={`px-1.5 py-0.5 rounded ${t.kbd}`}>2</kbd> 学习中 ·{' '}
                  <kbd className={`px-1.5 py-0.5 rounded ${t.kbd}`}>3</kbd> 不认识
                </p>
              </div>
            ) : (
              <>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-baseline gap-2">
                      <h3 className="text-xl font-bold">{selectedWord.lemma}</h3>
                      {selectedWord.surface.toLowerCase() !== selectedWord.lemma && (
                        <span className="text-xs opacity-60">({selectedWord.surface})</span>
                      )}
                    </div>
                    <div className="flex items-center gap-2 mt-1 text-xs opacity-70">
                      {selectedWord.phonetic && <span>{selectedWord.phonetic}</span>}
                      {selectedWord.cefr && (
                        <span className="px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-700 dark:text-amber-300 font-medium">
                          {selectedWord.cefr}
                        </span>
                      )}
                      <span>Zipf {selectedWord.zipf}</span>
                      <span>· 查词 {selectedWord.lookup_count} 次</span>
                    </div>
                  </div>
                  <span
                    className={`text-xs px-2 py-0.5 rounded-full font-medium ${
                      MASTERY_LABELS[selectedWord.mastery]?.color || 'bg-slate-100 text-slate-700'
                    }`}
                  >
                    {MASTERY_LABELS[selectedWord.mastery]?.label ?? '未知'}
                  </span>
                </div>

                <div className="pt-2 border-t border-black/10 dark:border-white/10">
                  {wordLoading ? (
                    <p className="text-xs opacity-50">查询中...</p>
                  ) : selectedWord.zh_short ? (
                    <div className="space-y-1">
                      <p className="text-base font-medium">{selectedWord.zh_short}</p>
                      {selectedWord.zh_detail && (
                        <p className="text-xs opacity-75 leading-relaxed">{selectedWord.zh_detail}</p>
                      )}
                    </div>
                  ) : (
                    <p className="text-xs opacity-60">本地词典暂未收录，可点击下方按钮由 AI 生成语境释义。</p>
                  )}
                </div>

                <div className="grid grid-cols-3 gap-2 pt-2">
                  <button
                    onClick={() => handleMarkMastery(4)}
                    className="flex items-center justify-center gap-1 py-2 px-2 rounded-xl text-xs font-medium bg-emerald-600 text-white hover:bg-emerald-700 transition"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    已掌握 (1)
                  </button>
                  <button
                    onClick={() => handleMarkMastery(2)}
                    className="flex items-center justify-center gap-1 py-2 px-2 rounded-xl text-xs font-medium bg-amber-500/15 text-amber-700 dark:text-amber-300 hover:bg-amber-500/25 transition"
                  >
                    学习中 (2)
                  </button>
                  <button
                    onClick={() => handleMarkMastery(0)}
                    className="flex items-center justify-center gap-1 py-2 px-2 rounded-xl text-xs font-medium bg-rose-500/15 text-rose-700 dark:text-rose-300 hover:bg-rose-500/25 transition"
                  >
                    <HelpCircle className="w-3.5 h-3.5" />
                    不认识 (3)
                  </button>
                </div>

                {/* Word Context AI */}
                <div className="pt-2 border-t border-black/10 dark:border-white/10 space-y-2">
                  <button
                    onClick={handleWordContextAI}
                    disabled={wordAILoading}
                    className="w-full flex items-center justify-center gap-1.5 py-2 rounded-xl text-xs font-medium border border-amber-500/40 text-amber-700 dark:text-amber-300 hover:bg-amber-500/10 transition disabled:opacity-50"
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    {wordAILoading ? 'AI 分析语境中...' : 'AI 语境精确释义'}
                  </button>

                  {wordAI && (
                    <div className="p-3 rounded-xl bg-amber-500/10 text-xs space-y-1">
                      <div className="font-semibold">
                        语境义：{wordAI.contextual_meaning}{' '}
                        {wordAI.pos && <span className="opacity-60">({wordAI.pos})</span>}
                      </div>
                      <p className="opacity-85 leading-relaxed">{wordAI.explanation}</p>
                    </div>
                  )}
                </div>
              </>
            )}
          </div>
        </aside>
      </div>
      {/* Weightless 350ms Hover Whisper Tooltip */}
      {whisperTip && (
        <div
          style={{
            position: 'fixed',
            left: `${whisperTip.x}px`,
            top: `${whisperTip.y}px`,
            transform: 'translate(-50%, -100%)',
          }}
          className="z-50 pointer-events-none px-2.5 py-1 rounded-lg bg-slate-900/90 text-white text-xs shadow-md whitespace-nowrap"
        >
          {whisperTip.meaning}
        </div>
      )}

      {/* Mobile Bottom Reading Action Bar (Thumb-friendly pagination & tools) */}
      {!selectedWord && !paraAnalysis && !selectionResult && (
        <nav className={`md:hidden fixed bottom-0 inset-x-0 z-30 border-t backdrop-blur pb-safe ${t.header}`}>
          <div className="grid grid-cols-5 h-12 items-center text-xs">
            <button
              disabled={offset === 0}
              onClick={goPrevPage}
              className="flex items-center justify-center gap-0.5 h-full disabled:opacity-35"
            >
              <ChevronLeft className="w-4 h-4" /> 上页
            </button>
            <button
              onClick={() => setShowToc(!showToc)}
              className="flex items-center justify-center gap-1 h-full"
            >
              <List className="w-4 h-4" /> 目录
            </button>
            <div className={`text-center text-[11px] font-mono ${t.muted}`}>{progressPct}%</div>
            <button
              onClick={handleTranslatePage}
              disabled={pageTranslating}
              className="flex items-center justify-center gap-1 h-full"
            >
              <Languages className="w-4 h-4" /> {pageTranslating ? '...' : '译本页'}
            </button>
            <button
              disabled={!data || offset + PAGE_SIZE >= data.total_paragraphs}
              onClick={goNextPage}
              className="flex items-center justify-center gap-0.5 h-full disabled:opacity-35"
            >
              下页 <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </nav>
      )}

      {/* Floating Selection Toolbar */}
      {selectionBox && (
        <div
          style={{
            position: 'fixed',
            left: `${selectionBox.x}px`,
            top: `${selectionBox.y}px`,
            transform: 'translate(-50%, -100%)',
          }}
          className="z-50 flex items-center gap-1 bg-slate-900 text-white px-2 py-1.5 rounded-xl shadow-lg text-xs"
        >
          <button
            onClick={() => handleSelectionAction('translate')}
            className="px-2 py-1 rounded-lg hover:bg-white/15 transition"
          >
            翻译选中
          </button>
          <button
            onClick={() => handleSelectionAction('phrase')}
            className="px-2 py-1 rounded-lg hover:bg-white/15 transition"
          >
            短语解析
          </button>
          <button
            onClick={() => handleSelectionAction('save')}
            className="px-2 py-1 rounded-lg bg-amber-600 hover:bg-amber-700 transition font-medium"
          >
            + 存短语
          </button>
        </div>
      )}
    </div>
  );
};
