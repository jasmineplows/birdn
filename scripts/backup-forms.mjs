import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';

const API = 'https://api.netlify.com/api/v1';
const SITE_NAME = 'birdn';
const PER_PAGE = 100;
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

const token = process.env.NETLIFY_AUTH_TOKEN;
if (!token) {
  console.error('Backup failed: NETLIFY_AUTH_TOKEN is required');
  process.exit(1);
}

async function getPages(route, params = {}) {
  const items = [];
  for (let page = 1; ; page++) {
    const query = new URLSearchParams({ ...params, page, per_page: PER_PAGE });
    const res = await fetch(`${API}${route}?${query}`, {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!res.ok) throw new Error(`GET ${route} failed with HTTP ${res.status}`);
    const batch = await res.json();
    if (!Array.isArray(batch)) throw new Error(`GET ${route} returned an unexpected response`);
    items.push(...batch);
    if (batch.length < PER_PAGE) return items;
  }
}

async function resolveSiteId() {
  if (process.env.NETLIFY_SITE_ID) return process.env.NETLIFY_SITE_ID;
  const statePath = path.join(root, '.netlify', 'state.json');
  if (fs.existsSync(statePath)) {
    const { siteId } = JSON.parse(fs.readFileSync(statePath, 'utf8'));
    if (siteId) return siteId;
  }
  const site = (await getPages('/sites')).find((s) => s.name === SITE_NAME);
  if (!site) throw new Error(`Netlify site "${SITE_NAME}" not found`);
  return site.id;
}

async function main() {
  const siteId = await resolveSiteId();
  const forms = [];
  for (const form of await getPages(`/sites/${siteId}/forms`)) {
    const verified = await getPages(`/forms/${form.id}/submissions`, { state: 'verified' });
    const spam = await getPages(`/forms/${form.id}/submissions`, { state: 'spam' });
    forms.push({
      id: form.id,
      name: form.name,
      submission_count: form.submission_count,
      counts: { verified: verified.length, spam: spam.length },
      verified,
      spam,
    });
  }

  const createdAt = new Date().toISOString();
  const dir = path.resolve(process.argv[2] || process.env.BACKUP_DIR || path.join(root, 'backups'));
  const stamp = createdAt.replace(/[:.]/g, '-');
  const file = path.join(dir, `forms-${stamp}-${crypto.randomUUID().slice(0, 8)}.json`);
  fs.mkdirSync(dir, { recursive: true, mode: 0o700 });
  fs.writeFileSync(file, JSON.stringify({ createdAt, siteId, forms }, null, 2), { flag: 'wx', mode: 0o600 });

  const verifiedTotal = forms.reduce((n, f) => n + f.counts.verified, 0);
  const spamTotal = forms.reduce((n, f) => n + f.counts.spam, 0);
  console.log(`Wrote ${file}`);
  console.log(`forms: ${forms.length}, verified: ${verifiedTotal}, spam: ${spamTotal}`);
}

main().catch((err) => {
  console.error(`Backup failed: ${err.message}`);
  process.exit(1);
});
