'use strict';

/**
 * SecretGator preload — 唯一允许渲染进程接触主进程的通道。
 * 只暴露必要的函数，绝不暴露 ipcRenderer 原始对象或 Node 能力。
 * 契约见 docs/CONTRACT.md §1、§4。
 */

const { contextBridge, ipcRenderer } = require('electron');

function safeVersions() {
  try {
    return {
      electron: String((process.versions && process.versions.electron) || ''),
      chrome: String((process.versions && process.versions.chrome) || ''),
    };
  } catch {
    return { electron: '', chrome: '' };
  }
}

/**
 * 订阅窗口最大化状态变化。
 * @param {(isMaximized: boolean) => void} callback
 * @returns {() => void} 取消订阅
 */
function onMaximizeChange(callback) {
  if (typeof callback !== 'function') return () => {};
  const listener = (_event, isMaximized) => {
    try {
      callback(Boolean(isMaximized));
    } catch {
      /* 渲染进程回调异常不应影响主进程 */
    }
  };
  ipcRenderer.on('window:maximized', listener);
  return () => {
    ipcRenderer.removeListener('window:maximized', listener);
  };
}

const api = {
  /**
   * 获取本地引擎运行时信息。
   * 后端尚未就绪时返回 null（前端据此显示"本地引擎启动中…"）。
   * @returns {Promise<{apiBase: string, token: string, version: string, dev: boolean} | null>}
   */
  getRuntime: () => ipcRenderer.invoke('runtime:get'),
  window: {
    minimize: () => ipcRenderer.invoke('window:minimize'),
    maximize: () => ipcRenderer.invoke('window:maximize'),
    close: () => ipcRenderer.invoke('window:close'),
    isMaximized: () => ipcRenderer.invoke('window:is-maximized'),
    onMaximizeChange,
  },
  versions: safeVersions(),
};

contextBridge.exposeInMainWorld('secretgator', Object.freeze(api));
