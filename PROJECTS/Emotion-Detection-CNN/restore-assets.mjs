import {readFile, writeFile, mkdir} from 'node:fs/promises';
import {dirname} from 'node:path';
import {createHash} from 'node:crypto';
import {gunzipSync} from 'node:zlib';
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
const manifest = JSON.parse(await readFile(new URL('./asset-manifest.json', import.meta.url)));
const failures = [];
for (const asset of manifest) {
  const target = new URL(asset.path, import.meta.url);
  const current = await readFile(target).catch(() => null);
  if (current && hash(current) === asset.sha256) continue;
  if (asset.gzip) {
    const packed = await readFile(new URL(asset.gzip, import.meta.url)).catch(() => null);
    if (packed) {
      const bytes = gunzipSync(packed);
      if (hash(bytes) === asset.sha256) {
        await mkdir(dirname(target.pathname), {recursive: true});
        await writeFile(target, bytes);
        continue;
      }
    }
  }
  let obtained = false;
  for (const url of asset.urls) {
    try {
      const res = await fetch(url, {signal: AbortSignal.timeout(90000)});
      if (!res.ok) throw new Error('HTTP '+res.status);
      const bytes = Buffer.from(await res.arrayBuffer());
      if (hash(bytes) !== asset.sha256) throw new Error('SHA-256 mismatch');
      await mkdir(dirname(target.pathname), {recursive: true});
      await writeFile(target, bytes);
      obtained = true;
      break;
    } catch (err) { console.warn(asset.path+': '+err.message); }
  }
  if (!obtained) failures.push(asset.path);
}
if (failures.length) {
  console.error('Restore missing assets from the original gowda-emotion-detection-cnn.zip archive:', failures);
  process.exitCode = 1;
} else {
  console.log('All manifest assets verified.');
}
