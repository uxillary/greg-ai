import { copyFile, lstat, mkdir, readdir } from 'node:fs/promises';

const source = new URL('./', import.meta.url);
const destination = new URL('./dist/', source);
const assets = new Set([
  'index.html', 'setup.html', 'Greg-Setup.txt', 'styles.css', 'script.js', 'favicon.svg', 'favicon.ico', 'carbon.svg',
  'wordmark.svg', 'studio.png', 'speak.png', 'social.png', 'sitemap.xml',
  'fonts/SpaceGrotesk.ttf', 'fonts/OFL.txt',
]);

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
for (const asset of assets) {
  const file = new URL(asset, source);
  if (!(await lstat(file)).isFile()) throw new Error('Expected a regular file: ' + asset);
  await copyFile(file, new URL(asset, destination));
}
console.log(`Built ${assets.size} public files in website/dist.`);
