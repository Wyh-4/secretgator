/**
 * npm run icon —— 用 backend/.venv 的 Python + Pillow 生成 build/icon.png 与 build/icon.ico。
 * 缺少 Pillow 时自动安装。
 */

import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { BUILD_DIR, ROOT, VENV_PYTHON, humanSize, log, requirePath, run } from './_shared.mjs';

const ICON_PNG = path.join(BUILD_DIR, 'icon.png');
const ICON_ICO = path.join(BUILD_DIR, 'icon.ico');

function hasPillow() {
  const result = spawnSync(VENV_PYTHON, ['-c', 'import PIL; print(PIL.__version__)'], {
    encoding: 'utf8',
    windowsHide: true,
  });
  if (result.status === 0) {
    log(`Pillow 已安装：${(result.stdout || '').trim()}`);
    return true;
  }
  return false;
}

async function main() {
  requirePath(VENV_PYTHON, '缺少 backend/.venv，请先初始化 Python 虚拟环境。');

  if (!hasPillow()) {
    log('未检测到 Pillow，正在安装…');
    const code = await run(VENV_PYTHON, ['-m', 'pip', 'install', '--disable-pip-version-check', 'pillow'], {
      cwd: ROOT,
    });
    if (code !== 0) throw new Error(`Pillow 安装失败（退出码 ${code}）。`);
  }

  const code = await run(VENV_PYTHON, [path.join(ROOT, 'scripts', 'make-icon.py')], { cwd: ROOT });
  if (code !== 0) throw new Error(`图标生成失败（退出码 ${code}）。`);

  requirePath(ICON_ICO, '图标生成后仍找不到 build/icon.ico。');
  requirePath(ICON_PNG, '图标生成后仍找不到 build/icon.png。');
  log(`图标就绪：icon.ico ${humanSize(fs.statSync(ICON_ICO).size)}，icon.png ${humanSize(fs.statSync(ICON_PNG).size)}`);
}

main().catch((error) => {
  console.error(`[secretgator] ✗ ${error.message}`);
  process.exit(1);
});
