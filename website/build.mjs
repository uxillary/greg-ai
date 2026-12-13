import { cp, mkdir } from 'node:fs/promises';

const source = new URL('./', import.meta.url);
const destination = new URL('./dist/', source);
const assets = ['index.html', 'styles.css', 'script.js', 'favicon.svg', 'carbon.svg', 'wordmark.svg', 'fonts'];
await mkdir(destination, { recursive: true });
for (const asset of assets) {
  await cp(new URL(asset, source), new URL(asset, destination), { recursive: true });
}
console.log(`Built ${assets.length} static assets in website/dist.`);
