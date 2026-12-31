import { readdirSync, readFileSync, statSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const dist = fileURLToPath(new URL('../dist/', import.meta.url));
const limitBytes = 20 * 1024 * 1024;

function walk(dir) {
  const out = [];
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    const st = statSync(p);
    if (st.isDirectory()) out.push(...walk(p));
    else out.push(p);
  }
  return out;
}

let rawBytes = 0;
let gzBytes = 0;
const rows = [];
for (const file of walk(dist).sort()) {
  const buf = readFileSync(file);
  const gz = gzipSync(buf, { level: 9 }).length;
  rawBytes += buf.length;
  gzBytes += gz;
  rows.push({ file: relative(dist, file), raw: buf.length, gz });
}

rows.sort((a, b) => b.gz - a.gz);
console.log('file\traw_bytes\tgzip_bytes');
for (const row of rows) console.log(`${row.file}\t${row.raw}\t${row.gz}`);
console.log(`TOTAL\t${rawBytes}\t${gzBytes}`);
console.log(`bundle budget: ${gzBytes} gzip bytes / ${limitBytes} limit (${((gzBytes / limitBytes) * 100).toFixed(2)}%)`);
if (gzBytes >= limitBytes) {
  console.error('FAIL: gzipped static bundle exceeds 20 MB budget');
  process.exit(1);
}
console.log('PASS: gzipped static bundle under 20 MB');
