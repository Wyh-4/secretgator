import { chmodSync, existsSync } from 'node:fs';
import { join } from 'node:path';

/** electron-builder afterPack：Linux/macOS 下确保后端二进制可执行。 */
export default async function afterPack(context) {
  if (context.electronPlatformName === 'win32') return;
  const resources = context.appOutDir.includes('.app')
    ? join(context.appOutDir, 'Contents', 'Resources')
    : join(context.appOutDir, 'resources');
  const binary = join(resources, 'secretgator-backend');
  if (existsSync(binary)) {
    chmodSync(binary, 0o755);
    console.log(`[afterPack] chmod +x ${binary}`);
  }
}
