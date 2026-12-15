import React, { useEffect, useState } from 'react';
import { BookOpen, Check, Cpu, FolderSearch, Globe, Plus, SlidersHorizontal, X, Zap } from 'lucide-react';
import { api } from '../api';
import type { AppInfo, LLMProfileInfo, UserProfile } from '../types';

interface SettingsModalProps {
  profile: UserProfile;
  appInfo?: AppInfo | null;
  onProfileChange: (next: UserProfile) => void;
  onClose: () => void;
}

const CEFR_VOCAB_MAP: Record<UserProfile['cefr_level'], number> = {
  A1: 1000,
  A2: 2000,
  B1: 4500,
  B2: 7500,
  C1: 11000,
  C2: 15000,
};

export const SettingsModal: React.FC<SettingsModalProps> = ({
  profile,
  appInfo,
  onProfileChange,
  onClose,
}) => {
  const isTrial = appInfo?.app_mode === 'web_trial';
  const [activeTab, setActiveTab] = useState<'reading' | 'model'>('reading');

  // Reading preferences state
  const [cefr, setCefr] = useState<UserProfile['cefr_level']>(profile.cefr_level);
  const [vocabSize, setVocabSize] = useState(profile.vocab_size);
  const [density, setDensity] = useState(profile.annotation_density);
  const [readingMode, setReadingMode] = useState<UserProfile['reading_mode']>(profile.reading_mode);
  const [autoSyntax, setAutoSyntax] = useState(Boolean(profile.auto_syntax));
  const [prefSaved, setPrefSaved] = useState(false);

  // LLM settings state
  const [models, setModels] = useState<LLMProfileInfo[]>([]);
  const [editingKey, setEditingKey] = useState<string>('local_qwen');
  const [label, setLabel] = useState('');
  const [providerType, setProviderType] = useState<'openai_compat' | 'local_gguf'>('openai_compat');
  const [baseUrl, setBaseUrl] = useState('');
  const [modelName, setModelName] = useState('');
  const [modelPath, setModelPath] = useState('');
  const [scannedFiles, setScannedFiles] = useState<string[]>([]);
  const [scanMsg, setScanMsg] = useState('');
  const [apiKey, setApiKey] = useState('');
  const [saving, setSaving] = useState(false);
  const [testResult, setTestResult] = useState<{ ok: boolean; msg: string } | null>(null);
  const [testing, setTesting] = useState(false);

  const loadModels = async () => {
    const list = await api.getLLMSettings();
    setModels(list);
    const target = list.find((m) => m.key === editingKey) || list[0];
    if (target) selectForEdit(target);
  };

  useEffect(() => {
    loadModels();
  }, []);

  const selectForEdit = (m: LLMProfileInfo) => {
    setEditingKey(m.key);
    setLabel(m.label);
    setProviderType(m.provider_type || 'openai_compat');
    setBaseUrl(m.base_url || '');
    setModelName(m.model);
    setModelPath(m.model_path || '');
    setScannedFiles([]);
    setScanMsg('');
    setApiKey('');
    setTestResult(null);
  };

  const handleSaveReadingPrefs = async () => {
    const updated = await api.updateProfile({
      cefr_level: cefr,
      vocab_size: vocabSize,
      annotation_density: density,
      reading_mode: readingMode,
      auto_syntax: autoSyntax,
    });
    onProfileChange(updated);
    setPrefSaved(true);
    setTimeout(() => setPrefSaved(false), 2000);
  };

  const handleScanPath = async () => {
    if (!modelPath.trim()) return;
    const res = await api.scanModelPath(modelPath.trim());
    setScannedFiles(res.files);
    setScanMsg(res.message);
    if (res.files.length === 1) setModelPath(res.files[0]);
  };

  const handleSaveModel = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setTestResult(null);
    try {
      const updatedList = await api.saveLLMSetting({
        key: editingKey,
        label,
        provider_type: providerType,
        base_url: baseUrl,
        model: modelName,
        model_path: modelPath,
        api_key: apiKey || undefined,
      });
      setModels(updatedList);
      setApiKey('');
      setTestResult({ ok: true, msg: '模型配置已保存' });
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const updatedList = await api.saveLLMSetting({
        key: editingKey,
        label,
        provider_type: providerType,
        base_url: baseUrl,
        model: modelName,
        model_path: modelPath,
        api_key: apiKey || undefined,
      });
      setModels(updatedList);
      const res = await api.testLLMSetting(editingKey);
      if (res.ok) {
        setTestResult({ ok: true, msg: `连接成功！模型 [${res.model}] 回复: ${res.reply}` });
      } else {
        setTestResult({ ok: false, msg: res.message || '连接失败' });
      }
    } finally {
      setTesting(false);
    }
  };

  const handleActivate = async (key: string) => {
    const next = await api.updateProfile({ active_llm_profile: key });
    onProfileChange(next);
    loadModels();
  };

  const handleAddCustom = (type: 'openai_compat' | 'local_gguf') => {
    const key = `custom_${Date.now().toString().slice(-4)}`;
    setEditingKey(key);
    setProviderType(type);
    if (type === 'local_gguf') {
      setLabel('本地 GGUF 模型');
      setBaseUrl('');
      setModelName('qwen2.5-gguf');
      setModelPath('E:\\models\\qwen2.5-7b.gguf');
    } else {
      setLabel('自定义云端 API');
      setBaseUrl('https://api.openai.com/v1');
      setModelName('gpt-4o-mini');
      setModelPath('');
    }
    setScannedFiles([]);
    setScanMsg('');
    setApiKey('');
    setTestResult(null);
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/45 backdrop-blur-xs flex items-end sm:items-center justify-center sm:p-4">
      <div className="bg-white rounded-t-3xl sm:rounded-2xl border border-slate-200 shadow-2xl w-full max-w-2xl max-h-[88vh] flex flex-col overflow-hidden">
        {/* Header + Tabs */}
        <div className="px-5 pt-4 pb-3 border-b border-slate-100 flex items-center justify-between gap-3">
          <div className="flex bg-slate-100 p-1 rounded-xl text-xs">
            <button
              onClick={() => setActiveTab('reading')}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg font-medium transition ${
                activeTab === 'reading' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600'
              }`}
            >
              <SlidersHorizontal className="w-3.5 h-3.5 text-amber-600" /> 阅读基础设置
            </button>
            {!isTrial && (
              <button
                onClick={() => setActiveTab('model')}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg font-medium transition ${
                  activeTab === 'model' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600'
                }`}
              >
                <Cpu className="w-3.5 h-3.5 text-amber-600" /> AI 模型与 API
              </button>
            )}
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-full hover:bg-slate-100 text-slate-500"
            aria-label="关闭设置"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Body */}
        <div className="overflow-y-auto flex-1">
          {activeTab === 'reading' ? (
            <div className="p-5 sm:p-6 space-y-5 text-sm">
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-2">
                  当前英语水平 (CEFR)
                </label>
                <div className="grid grid-cols-6 gap-1.5">
                  {(['A1', 'A2', 'B1', 'B2', 'C1', 'C2'] as const).map((lvl) => (
                    <button
                      key={lvl}
                      onClick={() => {
                        setCefr(lvl);
                        setVocabSize(CEFR_VOCAB_MAP[lvl]);
                      }}
                      className={`py-2.5 rounded-xl text-xs font-semibold border transition ${
                        cefr === lvl
                          ? 'bg-amber-600 text-white border-amber-600 shadow-xs'
                          : 'border-slate-200 text-slate-700 hover:bg-slate-50'
                      }`}
                    >
                      {lvl}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <div className="flex justify-between text-xs mb-1.5">
                  <span className="font-semibold text-slate-600">词汇量阈值</span>
                  <span className="font-mono font-bold text-amber-700">
                    {vocabSize.toLocaleString()} 词
                  </span>
                </div>
                <input
                  type="range"
                  min={1000}
                  max={20000}
                  step={500}
                  value={vocabSize}
                  onChange={(e) => setVocabSize(Number(e.target.value))}
                  className="w-full accent-amber-600 h-2"
                />
                <p className="text-[11px] text-slate-400 mt-1">
                  词汇量越低，系统自动标注的生词和难度分级颜色越丰富
                </p>
              </div>

              <div>
                <div className="flex justify-between text-xs mb-1.5">
                  <span className="font-semibold text-slate-600">行上微注密度上限</span>
                  <span className="font-mono font-bold text-slate-800">
                    {Math.round(density * 100)}%
                  </span>
                </div>
                <input
                  type="range"
                  min={0.03}
                  max={0.22}
                  step={0.01}
                  value={density}
                  onChange={(e) => setDensity(Number(e.target.value))}
                  className="w-full accent-amber-600 h-2"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-2">
                  默认阅读模式
                </label>
                <div className="grid grid-cols-3 gap-2">
                  {[
                    { key: 'original', label: '纯净原文', desc: '无自动注音' },
                    { key: 'adaptive', label: '智能伴读', desc: '分级微注+猜词' },
                    { key: 'intensive', label: '深度精读', desc: '高密度直接释义' },
                  ].map((m) => (
                    <button
                      key={m.key}
                      onClick={() => setReadingMode(m.key as UserProfile['reading_mode'])}
                      className={`p-3 rounded-xl border text-left transition ${
                        readingMode === m.key
                          ? 'border-amber-500 bg-amber-50/70'
                          : 'border-slate-200 hover:bg-slate-50'
                      }`}
                    >
                      <div className="text-xs font-semibold text-slate-900">{m.label}</div>
                      <div className="text-[11px] text-slate-500 mt-0.5">{m.desc}</div>
                    </button>
                  ))}
                </div>
              </div>

              <label className="flex items-center justify-between p-3.5 rounded-xl bg-slate-50 border border-slate-200/70 cursor-pointer">
                <div className="flex items-center gap-2.5">
                  <BookOpen className="w-4 h-4 text-amber-600" />
                  <div>
                    <div className="text-xs font-semibold text-slate-900">默认开启句型拆解</div>
                    <div className="text-[11px] text-slate-500">打开文章时自动解析首段长难句主干</div>
                  </div>
                </div>
                <input
                  type="checkbox"
                  checked={autoSyntax}
                  onChange={(e) => setAutoSyntax(e.target.checked)}
                  className="accent-amber-600 w-4 h-4"
                />
              </label>

              <div className="flex items-center justify-between pt-2">
                {prefSaved ? (
                  <span className="text-xs text-emerald-600 font-medium">✓ 阅读设置已保存并生效</span>
                ) : (
                  <span />
                )}
                <button
                  onClick={handleSaveReadingPrefs}
                  className="px-6 py-2.5 rounded-xl bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800"
                >
                  保存阅读设置
                </button>
              </div>

              {isTrial && (
                <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 flex items-center justify-between gap-3 text-xs">
                  <div>
                    <div className="font-semibold text-amber-900">想要无限 AI 解析与本地大模型？</div>
                    <div className="text-amber-700 mt-0.5">下载桌面端可自由配置 API Key 与本地 .gguf 模型</div>
                  </div>
                  <a
                    href={appInfo?.desktop_download_url || '#'}
                    target="_blank"
                    rel="noreferrer"
                    className="px-3 py-2 rounded-lg bg-amber-600 text-white font-semibold shrink-0 hover:bg-amber-700"
                  >
                    下载桌面版
                  </a>
                </div>
              )}
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-12">
              {/* Left profile list */}
              <div className="md:col-span-5 border-b md:border-b-0 md:border-r border-slate-100 p-4 space-y-2 bg-slate-50/70">
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-semibold text-slate-500 uppercase">模型配置</span>
                  <div className="flex gap-2">
                    <button
                      onClick={() => handleAddCustom('local_gguf')}
                      className="text-[11px] flex items-center gap-0.5 text-emerald-700 hover:underline"
                    >
                      <Plus className="w-3 h-3" /> 本地文件
                    </button>
                    <button
                      onClick={() => handleAddCustom('openai_compat')}
                      className="text-[11px] flex items-center gap-0.5 text-amber-700 hover:underline"
                    >
                      <Plus className="w-3 h-3" /> API
                    </button>
                  </div>
                </div>
                <div className="flex md:flex-col gap-2 overflow-x-auto pb-1 md:pb-0">
                  {models.map((m) => (
                    <div
                      key={m.key}
                      onClick={() => selectForEdit(m)}
                      className={`min-w-[150px] md:min-w-0 p-2.5 rounded-xl border cursor-pointer text-xs transition ${
                        editingKey === m.key
                          ? 'bg-white border-amber-400 shadow-xs'
                          : 'border-slate-200/60 md:border-transparent hover:bg-white/70'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-1">
                        <span className="font-medium text-slate-900 flex items-center gap-1.5 truncate">
                          {m.is_local ? (
                            <Cpu className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
                          ) : (
                            <Globe className="w-3.5 h-3.5 text-blue-600 shrink-0" />
                          )}
                          <span className="truncate">{m.label}</span>
                        </span>
                        {profile.active_llm_profile === m.key && (
                          <span className="px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-700 text-[10px] shrink-0">
                            使用中
                          </span>
                        )}
                      </div>
                      <div className="text-[11px] text-slate-400 mt-1 truncate">
                        {m.provider_type === 'local_gguf' ? m.model_path || m.model : m.model}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Right editor */}
              <form onSubmit={handleSaveModel} className="md:col-span-7 p-5 space-y-3 text-xs">
                <div className="flex gap-2 bg-slate-100 p-1 rounded-xl">
                  <button
                    type="button"
                    onClick={() => setProviderType('openai_compat')}
                    className={`flex-1 py-1.5 rounded-lg font-medium transition ${
                      providerType === 'openai_compat'
                        ? 'bg-white shadow-xs text-slate-900'
                        : 'text-slate-500'
                    }`}
                  >
                    云端 API / Ollama
                  </button>
                  <button
                    type="button"
                    onClick={() => setProviderType('local_gguf')}
                    className={`flex-1 py-1.5 rounded-lg font-medium transition ${
                      providerType === 'local_gguf'
                        ? 'bg-white shadow-xs text-slate-900'
                        : 'text-slate-500'
                    }`}
                  >
                    本地 GGUF 文件
                  </button>
                </div>

                <div>
                  <label className="block text-slate-600 mb-1 font-medium">配置名称</label>
                  <input
                    type="text"
                    required
                    value={label}
                    onChange={(e) => setLabel(e.target.value)}
                    className="w-full px-3 py-2 border border-slate-200 rounded-xl"
                  />
                </div>

                {providerType === 'local_gguf' ? (
                  <div className="space-y-2">
                    <label className="block text-slate-600 font-medium">
                      本地 .gguf 模型文件或文件夹路径
                    </label>
                    <div className="flex gap-2">
                      <input
                        type="text"
                        required
                        value={modelPath}
                        onChange={(e) => setModelPath(e.target.value)}
                        placeholder="如: E:\models\qwen2.5.gguf"
                        className="flex-1 px-3 py-2 border border-slate-200 rounded-xl font-mono"
                      />
                      <button
                        type="button"
                        onClick={handleScanPath}
                        className="flex items-center gap-1 px-3 py-2 rounded-xl border border-slate-200 hover:bg-slate-50 shrink-0"
                      >
                        <FolderSearch className="w-3.5 h-3.5 text-amber-600" /> 扫描
                      </button>
                    </div>
                    {scanMsg && <p className="text-[11px] text-slate-500">{scanMsg}</p>}
                    {scannedFiles.length > 1 && (
                      <select
                        value={modelPath}
                        onChange={(e) => setModelPath(e.target.value)}
                        className="w-full px-2.5 py-1.5 border border-slate-200 rounded-xl font-mono bg-slate-50"
                      >
                        {scannedFiles.map((f) => (
                          <option key={f} value={f}>
                            {f}
                          </option>
                        ))}
                      </select>
                    )}
                  </div>
                ) : (
                  <>
                    <div>
                      <label className="block text-slate-600 mb-1 font-medium">Base URL</label>
                      <input
                        type="url"
                        required
                        value={baseUrl}
                        onChange={(e) => setBaseUrl(e.target.value)}
                        placeholder="https://api.deepseek.com/v1"
                        className="w-full px-3 py-2 border border-slate-200 rounded-xl font-mono"
                      />
                    </div>

                    <div>
                      <label className="block text-slate-600 mb-1 font-medium">Model ID</label>
                      <input
                        type="text"
                        required
                        value={modelName}
                        onChange={(e) => setModelName(e.target.value)}
                        placeholder="deepseek-chat / qwen-plus"
                        className="w-full px-3 py-2 border border-slate-200 rounded-xl font-mono"
                      />
                    </div>

                    <div>
                      <label className="block text-slate-600 mb-1 font-medium">API Key</label>
                      <input
                        type="password"
                        value={apiKey}
                        onChange={(e) => setApiKey(e.target.value)}
                        placeholder={
                          models.find((m) => m.key === editingKey)?.masked_key
                            ? `已配置 (${models.find((m) => m.key === editingKey)?.masked_key})，留空保持不变`
                            : '输入 sk-...'
                        }
                        className="w-full px-3 py-2 border border-slate-200 rounded-xl font-mono"
                      />
                    </div>
                  </>
                )}

                {testResult && (
                  <div
                    className={`p-2.5 rounded-xl border ${
                      testResult.ok
                        ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                        : 'bg-rose-50 border-rose-200 text-rose-800'
                    }`}
                  >
                    {testResult.msg}
                  </div>
                )}

                <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={handleTest}
                      disabled={testing}
                      className="flex items-center gap-1 px-3 py-2 rounded-xl border border-slate-200 hover:bg-slate-50 font-medium"
                    >
                      <Zap className="w-3.5 h-3.5 text-amber-600" />
                      {testing ? '测试中...' : '测试连接'}
                    </button>
                    <button
                      type="button"
                      onClick={() => handleActivate(editingKey)}
                      className="flex items-center gap-1 px-3 py-2 rounded-xl bg-emerald-600 text-white hover:bg-emerald-700 font-medium"
                    >
                      <Check className="w-3.5 h-3.5" /> 设为当前
                    </button>
                  </div>
                  <button
                    type="submit"
                    disabled={saving}
                    className="px-4 py-2 rounded-xl bg-slate-900 text-white hover:bg-slate-800 font-medium"
                  >
                    {saving ? '保存中...' : '保存'}
                  </button>
                </div>
              </form>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
