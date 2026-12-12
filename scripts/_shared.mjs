/**
 * SecretGator 脚本公共工具（ESM，仅用 Node 内置模块）。
 * 被 scripts/*.mjs 复用：路径解析、子进程执行、进程树清理、HTTP 轮询。
 */

import { spawn } from 'node:child_process';
import net from 'node:net';
import path from 'node:path';
import fs from 'node:fs';
import os from 'node:os';
import { fileURLToPath } from 'node:url';

export const IS_WINDOWS = process.platform === 'win32';
export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
export const BACKEND_DIR = path.join(ROOT, 'backend');
export const FRONTEND_DIR = path.join(ROOT, 'frontend');
export const BUILD_DIR = path.join(ROOT, 'build');
export const ELECTRON_DIR = path.join(ROOT, 'electron');
export const SCRIPTS_DIR = path.join(ROOT, 'scripts');

export const VENV_PYTHON = IS_WINDOWS
  ? path.join(BACKEND_DIR, '.venv', 'Scripts', 'python.exe')
  : path.join(BACKEND_DIR, '.venv', 'bin', 'python');

export const NPM = IS_WINDOWS ? 'npm.cmd' : 'npm';

export const DEV_API_PORT = 8765;
export const DEV_API_BASE = `http://127.0.0.1:${DEV_API_PORT}`;
export const DEV_WEB_URL = 'http://localhost:5173';

export function log(message) {
  console.log(`[secretgator] ${message}`);
}

export function warn(message) {
  console.warn(`[secretgator] ⚠ ${message}`);
}

export function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/** 前置断言：文件/目录必须存在，否则带中文提示直接失败 */
export function requirePath(target, hint) {
  if (!fs.existsSync(target)) {
    throw new Error(`缺少 ${target}${hint ? `\n  → ${hint}` : ''}`);
  }
}

export function humanSize(bytes) {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  if (bytes >= 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${bytes} B`;
}

/**
 * 同步/异步执行命令，默认把 stdio 透传给当前终端。
 * @returns {Promise<number>} 退出码（spawn 失败会 reject）
 */
export function run(command, args, { cwd = ROOT, env = process.env, stdio = 'inherit' } = {}) {
  return new Promise((resolve, reject) => {
    log(`$ ${command} ${args.join(' ')}`);
    const child = spawn(command, args, { cwd, env, stdio, windowsHide: true, shell: false });
    child.once('error', (error) => reject(new Error(`无法执行 ${command}：${error.message}`)));
    child.once('close', (code, signal) => {
      if (signal) log(`进程被信号 ${signal} 终止`);
      resolve(code ?? 1);
    });
  });
}

/** 通过 npm 执行 frontend 脚本（.cmd 需要 shell，Windows 下用 shell:true） */
export function runNpm(args, options = {}) {
  return new Promise((resolve, reject) => {
    log(`$ npm ${args.join(' ')}`);
    const child = spawn(NPM, args, {
      cwd: options.cwd || ROOT,
      env: options.env || process.env,
      stdio: options.stdio || 'inherit',
      windowsHide: true,
      shell: IS_WINDOWS,
    });
    child.once('error', (error) => reject(new Error(`无法执行 npm：${error.message}`)));
    child.once('close', (code) => resolve(code ?? 1));
  });
}

/**
 * 杀掉进程整棵树。Windows 用 taskkill /T /F；其他平台先 SIGTERM 再 SIGKILL。
 * 永不抛出。
 */
export function killTree(pid) {
  return new Promise((resolve) => {
    if (!pid) {
      resolve(false);
      return;
    }
    if (IS_WINDOWS) {
      let settled = false;
      const done = (ok) => {
        if (settled) return;
        settled = true;
        resolve(ok);
      };
      try {
        const killer = spawn('taskkill', ['/PID', String(pid), '/T', '/F'], {
          stdio: 'ignore',
          windowsHide: true,
        });
        killer.once('close', () => done(true));
        killer.once('error', () => done(false));
      } catch {
        done(false);
      }
      // taskkill 极快；加个上限避免脚本挂死
      setTimeout(() => done(false), 10_000).unref?.();
      return;
    }
    try {
      process.kill(pid, 'SIGTERM');
    } catch {
      resolve(false);
      return;
    }
    setTimeout(() => {
      try {
        process.kill(pid, 'SIGKILL');
      } catch {
        /* 已退出 */
      }
      resolve(true);
    }, 1500).unref?.();
  });
}

/** 判断 TCP 端口是否已被监听 */
export function isPortInUse(port, host = '127.0.0.1') {
  return new Promise((resolve) => {
    const socket = net.connect({ port, host });
    const done = (inUse) => {
      socket.destroy();
      resolve(inUse);
    };
    socket.setTimeout(800);
    socket.once('connect', () => done(true));
    socket.once('timeout', () => done(false));
    socket.once('error', () => done(false));
  });
}

/**
 * 轮询一个 HTTP 地址直到返回 2xx。
 */
export async function waitForHttp(url, { attempts = 120, intervalMs = 250, timeoutMs = 3000 } = {}) {
  let lastError = '未知错误';
  for (let attempt = 1; attempt <= attempts; attempt += 1) {
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(timeoutMs) });
      if (response.ok) return response;
      lastError = `HTTP ${response.status}`;
    } catch (error) {
      lastError =
        error && (error.name === 'TimeoutError' || error.name === 'AbortError')
          ? '请求超时'
          : (error && error.cause && error.cause.code) || (error && error.message) || String(error);
    }
    if (attempt < attempts) await sleep(intervalMs);
  }
  throw new Error(`等待 ${url} 就绪失败（${attempts} 次尝试）：${lastError}`);
}

/** 创建一个临时配置目录（调用方负责清理） */
export function makeTempConfigDir(prefix = 'secretgator-') {
  return fs.mkdtempSync(path.join(os.tmpdir(), prefix));
}

export function removeDirQuietly(dir) {
  try {
    fs.rmSync(dir, { recursive: true, force: true });
  } catch {
    /* 临时目录清理失败不影响结果 */
  }
}

/** 读取 package.json（容错） */
export function readRootPackage() {
  try {
    return JSON.parse(fs.readFileSync(path.join(ROOT, 'package.json'), 'utf8'));
  } catch {
    return {};
  }
}

/** 解析 electron 可执行文件路径；未 npm install 时返回 null */
export async function resolveElectronBinary() {
  try {
    const { createRequire } = await import('node:module');
    const require = createRequire(import.meta.url);
    const binary = require('electron');
    if (typeof binary === 'string' && fs.existsSync(binary)) return binary;
    return null;
  } catch {
    return null;
  }
}
