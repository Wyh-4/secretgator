/**
 * npm run build:backend —— 用 PyInstaller 把 Python 内核打成单文件 exe。
 *
 * 产物：backend/dist/secretgator-backend.exe（electron-builder 的 extraResources 来源）。
 * 规格：backend/secretgator-backend.spec（onefile / console=False / 词表 datas / hiddenimports）。
 */

import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { BACKEND_DIR, VENV_PYTHON, humanSize, log, requirePath, run } from './_shared.mjs';

const SPEC_FILE = path.join(BACKEND_DIR, 'secretgator-backend.spec');
const ENTRY_FILE = path.join(BACKEND_DIR, 'app', 'main.py');
const DIST_EXE = path.join(BACKEND_DIR, 'dist', 'secretgator-backend.exe');

function hasPyInstaller() {
  const result = spawnSync(VENV_PYTHON, ['-c', 'import PyInstaller; print(PyInstaller.__version__)'], {
    cwd: BACKEND_DIR,
    encoding: 'utf8',
    windowsHide: true,
  });
  if (result.status === 0) {
    log(`PyInstaller 已安装：${(result.stdout || '').trim()}`);
    return true;
  }
  return false;
}

async function ensurePyInstaller() {
  if (hasPyInstaller()) return;
  log('未检测到 PyInstaller，正在安装（pyinstaller>=6.10）…');
  const code = await run(VENV_PYTHON, ['-m', 'pip', 'install', '--disable-pip-version-check', 'pyinstaller>=6.10'], {
    cwd: BACKEND_DIR,
  });
  if (code !== 0) throw new Error(`PyInstaller 安装失败（退出码 ${code}）。`);
  if (!hasPyInstaller()) throw new Error('PyInstaller 安装后仍无法导入，请手动检查 backend/.venv。');
}

async function main() {
  requirePath(VENV_PYTHON, '缺少 backend/.venv，请先初始化 Python 虚拟环境。');
  requirePath(ENTRY_FILE, '缺少后端入口 backend/app/main.py（由后端工程师提供）。');
  requirePath(SPEC_FILE, '缺少 PyInstaller 规格文件 backend/secretgator-backend.spec。');

  await ensurePyInstaller();

  log('开始 PyInstaller 打包（onefile，可能需要 1~3 分钟）…');
  const code = await run(
    VENV_PYTHON,
    [
      '-m',
      'PyInstaller',
      '--noconfirm',
      '--clean',
      '--log-level',
      'INFO',
      '--distpath',
      'dist',
      '--workpath',
      'build',
      'secretgator-backend.spec',
    ],
    { cwd: BACKEND_DIR }
  );
  if (code !== 0) throw new Error(`PyInstaller 打包失败（退出码 ${code}），请检查上方日志。`);

  requirePath(DIST_EXE, 'PyInstaller 未产出 backend/dist/secretgator-backend.exe，请检查 spec 中的 name 字段。');
  const stats = fs.statSync(DIST_EXE);
  if (stats.size < 1024 * 1024) {
    throw new Error(`产物体积异常（${humanSize(stats.size)}），疑似打包失败。`);
  }
  log(`后端构建完成：${DIST_EXE}（${humanSize(stats.size)}）`);
}

main().catch((error) => {
  console.error(`[secretgator] ✗ ${error.message}`);
  process.exit(1);
});
