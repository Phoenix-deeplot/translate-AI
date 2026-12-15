import React from 'react';
import { Cloud, Download, Laptop, Monitor, X } from 'lucide-react';
import type { AppInfo } from '../types';

interface DownloadModalProps {
  appInfo: AppInfo;
  onClose: () => void;
}

export const DownloadModal: React.FC<DownloadModalProps> = ({ appInfo, onClose }) => {
  return (
    <div className="fixed inset-0 z-50 bg-black/45 backdrop-blur-xs flex items-end sm:items-center justify-center sm:p-4">
      <div className="bg-white rounded-t-3xl sm:rounded-2xl border border-slate-200 shadow-2xl w-full max-w-md p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="font-bold text-slate-900 text-base">下载知树翻译桌面端</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              本地永久词库 · 无限 AI 解析 · 支持本地 .gguf 模型
            </p>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-full hover:bg-slate-100 text-slate-500"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="space-y-2.5">
          <a
            href={appInfo.desktop_download_url}
            target="_blank"
            rel="noreferrer"
            className="flex items-center justify-between p-3.5 rounded-xl border border-slate-200 hover:border-amber-400 hover:bg-amber-50/40 transition"
          >
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
                <Monitor className="w-5 h-5" />
              </div>
              <div>
                <div className="text-sm font-semibold text-slate-900">Windows (64位)</div>
                <div className="text-[11px] text-slate-500">解压后双击「知树翻译.exe」即可使用</div>
              </div>
            </div>
            <Download className="w-4 h-4 text-amber-600" />
          </a>

          {appInfo.desktop_mac_url && (
            <a
              href={appInfo.desktop_mac_url}
              target="_blank"
              rel="noreferrer"
              className="flex items-center justify-between p-3.5 rounded-xl border border-slate-200 hover:border-amber-400 hover:bg-amber-50/40 transition"
            >
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-xl bg-slate-100 text-slate-700 flex items-center justify-center">
                  <Laptop className="w-5 h-5" />
                </div>
                <div>
                  <div className="text-sm font-semibold text-slate-900">macOS (.app 压缩包)</div>
                  <div className="text-[11px] text-slate-500">Apple Silicon / Intel 通用</div>
                </div>
              </div>
              <Download className="w-4 h-4 text-amber-600" />
            </a>
          )}

          {appInfo.cn_mirror_url && (
            <a
              href={appInfo.cn_mirror_url}
              target="_blank"
              rel="noreferrer"
              className="flex items-center justify-between p-3 rounded-xl bg-slate-50 border border-slate-200/80 hover:bg-slate-100 transition text-xs"
            >
              <div className="flex items-center gap-2 text-slate-700 font-medium">
                <Cloud className="w-4 h-4 text-emerald-600" />
                <span>国内网盘备用通道（天翼云）</span>
              </div>
              <span className="text-slate-400">前往 →</span>
            </a>
          )}
        </div>
      </div>
    </div>
  );
};
