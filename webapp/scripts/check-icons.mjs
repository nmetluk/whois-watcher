// Literal candidates include dynamic icons selected from menus/status tables.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const literals = text => [...text.matchAll(/["']([a-z0-9_]+)["']/g)].map(match => match[1]);
const available = new Set(literals(fs.readFileSync(path.join(root, 'node_modules/material-symbols/index.d.ts'), 'utf8')));
const used = new Set();
function visit(folder) {
  for (const entry of fs.readdirSync(folder, { withFileTypes: true })) {
    const filename = path.join(folder, entry.name);
    if (entry.isDirectory() && entry.name !== 'test') visit(filename);
    else if (/\.tsx?$/.test(filename) && !/\.(test|spec)\.tsx?$/.test(filename)) {
      for (const candidate of literals(fs.readFileSync(filename, 'utf8'))) {
        if (available.has(candidate)) used.add(candidate);
      }
    }
  }
}
visit(path.join(root, 'src'));
const manifest = path.join(root, 'src/assets/icon-names.json');
if (process.argv.includes('--write')) fs.writeFileSync(manifest, JSON.stringify([...used].sort(), null, 2) + '\n');
else {
  const included = new Set(JSON.parse(fs.readFileSync(manifest, 'utf8')));
  const missing = [...used].filter(name => !included.has(name));
  if (missing.length) throw new Error(`Regenerate the icon font: missing ${missing.join(', ')}`);
}

if (!process.argv.includes('--write')) {
  const font = fs.readFileSync(path.join(root, 'src/assets/material-symbols-rounded-subset.woff2'));
  if (font.toString('ascii', 0, 4) !== 'wOF2' || font.length > 256 * 1024) {
    throw new Error('Icon font is invalid or exceeds the 256 KiB budget');
  }
}
