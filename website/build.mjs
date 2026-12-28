import { execFileSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { copyFile, lstat, mkdir, readdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

const source = new URL('./', import.meta.url);
const destination = new URL('./dist/', source);
const root = new URL('../', source);
const archive = 'Greg-0.1.0-preview.2.zip';
const assets = new Map([
  'index.html', 'styles.css', 'script.js', 'favicon.svg', 'favicon.ico', 'carbon.svg',
  'wordmark.svg', 'studio.png', 'speak.png', 'social.png', 'sitemap.xml',
  'fonts/SpaceGrotesk.ttf', 'fonts/OFL.txt',
].map(name => [name, new URL(name, source)]));
assets.set('Greg-Setup.txt', new URL('Greg-Setup.txt', root));
for (const name of [archive, archive + '.sha256']) {
  assets.set(name, new URL('output/releases/' + name, root));
}

// Reject stale output and links. Never copy directories or clear an existing folder.
for (const folder of ['', 'fonts/']) {
  const dir = new URL(folder, destination);
  await mkdir(dir, { recursive: true });
  if (!(await lstat(dir)).isDirectory()) throw new Error('Expected a regular build directory');
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    if (!folder && entry.name === 'fonts' && entry.isDirectory()) continue;
    if (!entry.isFile() || !assets.has(folder + entry.name)) {
      throw new Error('Unexpected item in website/dist. Review the folder before publishing.');
    }
  }
}
// Always package a clean allowlist from this checkout, never a working installation.
const localPython = new URL('.venv-studio/Scripts/python.exe', root);
const python = existsSync(localPython) ? fileURLToPath(localPython) :
  (process.platform === 'win32' ? 'python' : 'python3');
execFileSync(python, ['scripts/package-studio.py', '--combined'], { cwd: root, stdio: 'inherit' });
for (const [asset, file] of assets) {
  if (!(await lstat(file)).isFile()) throw new Error('Expected a regular file: ' + asset);
  await copyFile(file, new URL(asset, destination));
}
console.log(`Built ${assets.size} public files in website/dist.`);
