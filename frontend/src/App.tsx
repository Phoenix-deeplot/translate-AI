import { useCallback, useEffect, useState } from 'react';
import { api } from './api';
import { LibraryView } from './components/LibraryView';
import { ReaderView } from './components/ReaderView';
import type { AppInfo, DocumentSummary, UserProfile } from './types';

export function App() {
  const [appInfo, setAppInfo] = useState<AppInfo | null>(null);
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [activeDocId, setActiveDocId] = useState<number | null>(null);
  const [connError, setConnError] = useState<string>('');

  const refreshAppInfo = useCallback(async () => {
    try {
      const info = await api.getAppInfo();
      setAppInfo(info);
    } catch {
      // ignore
    }
  }, []);

  const loadInitial = useCallback(async () => {
    setConnError('');
    try {
      const [info, p, docs] = await Promise.all([
        api.getAppInfo(),
        api.getProfile(),
        api.listDocuments(),
      ]);
      setAppInfo(info);
      setProfile(p);
      setDocuments(docs);
    } catch (e: unknown) {
      setConnError(e instanceof Error ? e.message : '无法连接后端服务 (127.0.0.1:8000)');
    }
  }, []);

  useEffect(() => {
    loadInitial();
  }, [loadInitial]);

  if (connError) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center bg-[#f8f7f4] text-slate-700 gap-3 p-6">
        <p className="text-sm font-medium text-rose-700">连接后端失败：{connError}</p>
        <p className="text-xs text-slate-500">请确认后端已启动（backend/.venv/Scripts/python.exe run.py）</p>
        <button
          onClick={loadInitial}
          className="px-4 py-2 rounded-xl bg-slate-900 text-white text-xs font-medium hover:bg-slate-800"
        >
          重试连接
        </button>
      </div>
    );
  }

  if (!profile) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#f8f7f4] text-slate-500 text-sm">
        正在连接 知树翻译...
      </div>
    );
  }

  if (activeDocId !== null) {
    return (
      <ReaderView
        docId={activeDocId}
        profile={profile}
        appInfo={appInfo}
        onRefreshAppInfo={refreshAppInfo}
        onProfileChange={setProfile}
        onBack={() => {
          setActiveDocId(null);
          loadInitial();
        }}
      />
    );
  }

  return (
    <LibraryView
      documents={documents}
      profile={profile}
      appInfo={appInfo}
      onProfileChange={setProfile}
      onOpenDocument={setActiveDocId}
      onRefresh={loadInitial}
    />
  );
}

export default App;
