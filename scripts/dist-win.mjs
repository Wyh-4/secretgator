/**
 * npm run dist:win —— 完整 Windows 打包链路。
 *
 *   1. build:web      → frontend/dist/index.html
 *   2. build:backend  → backend/dist/secretgator-backend.exe
 *   3. 确认图标 build/icon.ico（缺失则用 Pillow 生成）
 *   4. electron-builder --win → dist_electron/（nsis 安装包 + portable 单文件）
 */

import fs from 'node:fs';
import path from 'node:path';
import {
  BACKEND_DIR,
  BUILD_DIR,
  FRONTEND_DIR,
  ROOT,
  VENV_PYTHON,
  humanSize,
  log,
  requirePath,
  runNpm,
  run,
  warn,
} from './_shared.mjs';

const FRONTEND_INDEX = path.join(FRONTEND_DIR, 'dist', 'index.html');
const BACKEND_EXE = path.join(BACKEND_DIR, 'dist', 'secretgator-backend.exe');
const ICON_ICO = path.join(BUILD_DIR, 'icon.ico');
const OUTPUT_DIR = path.join(ROOT, 'dist_electron');
const INSTALLER_SIZE_TARGET = 120 * 1024 * 1024; // 契约 §5：< 120MB

async function ensureIcon() {
  if (fs.existsSync(ICON_ICO) && fs.statSync(ICON_ICO).size > 0) {
    log(`图标已存在：${ICON_ICO}（${humanSize(fs.statSync(ICON_ICO).size)}）`);
    return;
  }
  warn('缺少 build/icon.ico，正在用 Pillow 生成…');
  requirePath(VENV_PYTHON, '缺少 backend/.venv，无法运行 scripts/make-icon.py。');
  const code = await run(VENV_PYTHON, [path.join(ROOT, 'scripts', 'make-icon.py')], { cwd: ROOT });
  if (code !== 0) throw new Error(`图标生成失败（退出码 ${code}）。`);
  requirePath(ICON_ICO, '图标生成后仍找不到 build/icon.ico。');
}

function listArtifacts() {
  if (!fs.existsSync(OUTPUT_DIR)) return [];
  return fs
    .readdirSync(OUTPUT_DIR, { withFileTypes: true })
    .filter((entry) => entry.isFile())
    .map((entry) => {
      const full = path.join(OUTPUT_DIR, entry.name);
      return { name: entry.name, size: fs.statSync(full).size, full };
    })
    .sort((a, b) => a.name.localeCompare(b.name));
}

async function main() {
  const startedAt = Date.now();

  log('步骤 1/4：构建前端');
  let code = await runNpm(['run', 'build:web']);
  if (code !== 0) throw new Error(`build:web 失败（退出码 ${code}）。`);
  requirePath(FRONTEND_INDEX, '前端构建产物缺失。');

  log('步骤 2/4：构建 Python 后端（PyInstaller onefile）');
  code = await runNpm(['run', 'build:backend']);
  if (code !== 0) throw new Error(`build:backend 失败（退出码 ${code}）。`);
  requirePath(BACKEND_EXE, '后端可执行文件缺失。');

  log('步骤 3/4：确认应用图标');
  await ensureIcon();

  log('步骤 4/4：electron-builder --win（nsis + portable），首次运行可能需要下载 electron-builder 依赖，请耐心等待');
  code = await runNpm(['exec', '--', 'electron-builder', '--win', '--publish', 'never']);
  if (code !== 0) throw new Error(`electron-builder 打包失败（退出码 ${code}）。`);

  const artifacts = listArtifacts();
  if (!artifacts.length) {
    throw new Error('electron-builder 未在 dist_electron/ 下产出安装包。');
  }
  const elapsed = ((Date.now() - startedAt) / 1000).toFixed(1);
  log(`打包完成（耗时 ${elapsed} 秒），产物：`);
  for (const artifact of artifacts) {
    const oversize = artifact.size > INSTALLER_SIZE_TARGET ? ' ⚠ 超过 120MB 目标' : '';
    console.log(`  - ${artifact.name}  ${humanSize(artifact.size)}${oversize}`);
  }
}

main().catch((error) => {
  console.error(`[secretgator] ✗ ${error.message}`);
  process.exit(1);
});
