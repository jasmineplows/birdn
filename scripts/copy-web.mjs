// Copies the game (index.html, audio/ and fonts/) into the Capacitor web dir (www/) so `npx cap sync ios`
// bundles it. index.html in the repo root stays the single source of truth
// (Netlify serves the repo root directly). Plain Node, no dependencies.
import { copyFileSync, cpSync, existsSync, mkdirSync, readFileSync, rmSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const { webDir } = JSON.parse(readFileSync(join(root, 'capacitor.config.json'), 'utf8'));
if (!webDir || ['.', './', '..', '../'].includes(webDir)) {
  throw new Error(`webDir must be a subfolder, got ${JSON.stringify(webDir)}`);
}

const out = join(root, webDir);
mkdirSync(out, { recursive: true });
copyFileSync(join(root, 'index.html'), join(out, 'index.html'));
console.log(`copied index.html -> ${webDir}/index.html`);
rmSync(join(out, 'audio'), { recursive: true, force: true });
if (existsSync(join(root, 'audio'))) {
  cpSync(join(root, 'audio'), join(out, 'audio'), { recursive: true });
  console.log(`copied audio/ -> ${webDir}/audio/`);
}
rmSync(join(out, 'fonts'), { recursive: true, force: true });
if (existsSync(join(root, 'fonts'))) {
  cpSync(join(root, 'fonts'), join(out, 'fonts'), { recursive: true });
  console.log(`copied fonts/ -> ${webDir}/fonts/`);
}
