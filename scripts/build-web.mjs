/**
 * npm run build:web —— 构建前端（Vite）。
 * 产物：frontend/dist/index.html 等（打包时作为 asar 内的界面资源）。
 */

import fs from 'node:fs';
import path from 'node:path';
import { FRONTEND_DIR, humanSize, log, requirePath, runNpm } from './_shared.mjs';

async function main() {
  requirePath(path.join(FRONTEND_DIR, 'package.json'), '前端工程尚未就绪（缺少 frontend/package.json）。');
  requirePath(path.join(FRONTEND_DIR, 'node_modules'), '前端依赖未安装，请先执行：npm --prefix frontend install');

  const code = await runNpm(['--prefix', 'frontend', 'run', 'build']);
  if (code !== 0) throw new Error(`前端构建失败（退出码 ${code}）。`);

  const indexHtml = path.join(FRONTEND_DIR, 'dist', 'index.html');
  requirePath(indexHtml, '前端构建没有产出 dist/index.html，请检查 frontend 的 build 脚本。');

  const stats = fs.statSync(indexHtml);
  log(`前端构建完成：${indexHtml}（${humanSize(stats.size)}，修改于 ${stats.mtime.toISOString()}）`);
}

main().catch((error) => {
  console.error(`[secretgator] ✗ ${error.message}`);
  process.exit(1);
});
