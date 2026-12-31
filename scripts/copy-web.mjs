// Copies the game into the Capacitor web dir (www/) so `npx cap sync ios`
// bundles it. index.html in the repo root stays the single source of truth
// (Netlify serves the repo root directly). Plain Node, no dependencies.
import { copyFileSync, mkdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const { webDir } = JSON.parse(readFileSync(join(root, 'capacitor.config.json'), 'utf8'));
if (!webDir || ['.', './', '..', '../'].includes(webDir)) {
  throw new Error(`webDir must be a subfolder, got ${JSON.stringify(webDir)}`);
}
const FILES = ['index.html']; // everything the game needs today

const out = join(root, webDir);
mkdirSync(out, { recursive: true });
for (const f of FILES) {
  copyFileSync(join(root, f), join(out, f));
  console.log(`copied ${f} -> ${webDir}/${f}`);
}
