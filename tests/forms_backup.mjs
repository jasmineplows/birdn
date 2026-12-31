import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const SITE = {"id":"4791436e-7d66-4b80-9a64-fdc107f5550c","name":"birdn"};

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'forms-backup-test-'));
try {
  const token = 'local-netlify-test-token';
  const fixture = path.join(tmp, 'fixture.json');
  const log = path.join(tmp, 'requests.jsonl');
  const preload = path.join(tmp, 'preload.mjs');

  const make = (form, state, n) => Array.from({length:n}, (_, i) => ({
    id: form + '-' + state + '-' + i, form_id: form, created_at: '2026-12-01T00:00:00Z',
    data: {name:'private-sample-value', description:'message ' + i, ip:'192.0.2.1'}
  }));
  const forms = Array.from({length:101}, (_, i) => ({
    id:'form-' + i, name:'form name ' + i, site_id:SITE.id,
    submission_count: i === 0 ? 205 : i === 1 ? 2 : 0, fields:[{name:'name'}]
  }));
  forms[2].submission_count = 0;
  const submissions = {};
  for (const f of forms) submissions[f.id] = {verified:[], spam:[]};
  submissions['form-0'] = {verified:make('form-0','verified',205), spam:make('form-0','spam',103)};
  submissions['form-1'] = {verified:make('form-1','verified',2), spam:[]};
  submissions['form-2'] = {verified:[], spam:make('form-2','spam',1)};

  const initial = {site:SITE, forms, submissions, token, fail:false};
  const save = d => fs.writeFileSync(fixture, JSON.stringify(d));
  save(initial);

  fs.writeFileSync(preload, 
String.raw`import fs from 'node:fs';
globalThis.fetch = async (input, init = {}) => {
  const req = input instanceof Request ? input : null;
  const url = new URL(req ? req.url : String(input));
  const method = (init.method || req?.method || 'GET').toUpperCase();
  const headers = new Headers(init.headers || req?.headers || {});
  const d = JSON.parse(fs.readFileSync(process.env.TEST_FIXTURE, 'utf8'));
  fs.appendFileSync(process.env.TEST_LOG, JSON.stringify({host:url.host, path:url.pathname, method, query:url.search}) + '\n');
  if (url.origin !== 'https://api.netlify.com' || method !== 'GET') throw new Error('Unexpected request');
  if (headers.get('authorization') !== 'Bearer ' + d.token) return Response.json({error:'unauthorized'}, {status:401});
  const page = Number(url.searchParams.get('page') || 1);
  const per = Math.min(Number(url.searchParams.get('per_page') || 100), 100);
  const list = items => {
    const start = (page - 1) * per;
    const last = Math.max(0, Math.ceil(items.length / per));
    const h = new Headers({'total':String(items.length)});
    const link = p => { const u = new URL(url); u.searchParams.set('page', String(p)); return '<' + u + '>'; };
    const links = [link(last) + '; rel="last"'];
    if (page < last) links.push(link(page + 1) + '; rel="next"');
    h.set('link', links.join(', '));
    return Response.json(items.slice(start, start + per), {headers:h});
  };
  const p = url.pathname;
  if (p === '/api/v1/sites') {
    const sites = Array.from({length:101}, (_,i) => ({id:'other-' + i, name:'other-' + i, url:'http://other-' + i + '.netlify.app'}));
    sites.push({id:d.site.id, name:d.site.name, url:'http://' + d.site.name + '.netlify.app', ssl_url:'https://' + d.site.name + '.netlify.app'});
    return list(sites);
  }
  if (p === '/api/v1/sites/' + d.site.id || p === '/api/v1/sites/' + d.site.name + '.netlify.app')
    return Response.json({id:d.site.id, name:d.site.name, url:'http://' + d.site.name + '.netlify.app'});
  if (p === '/api/v1/sites/' + d.site.id + '/forms') return list(d.forms);
  const m = p.match(/^\/api\/v1\/forms\/([^/]+)\/submissions$/);
  if (m && d.submissions[m[1]]) {
    const state = url.searchParams.get('state') || 'verified';
    if (d.fail && state === 'spam') return Response.json({error:'failure'}, {status:500});
    if (!['verified','spam'].includes(state)) return Response.json({error:'bad state'}, {status:400});
    return list(d.submissions[m[1]][state]);
  }
  return Response.json({error:'not found'}, {status:404});
};
`);

  const base = {...process.env};
  for (const k of ['NETLIFY_AUTH_TOKEN','NETLIFY_SITE_ID','BACKUP_DIR','NODE_OPTIONS']) delete base[k];
  Object.assign(base, {TEST_FIXTURE:fixture, TEST_LOG:log, NODE_OPTIONS:'--import=' + pathToFileURL(preload).href});

  function run(args, env = {}, ok = true) {
    const r = spawnSync(process.execPath, [path.join(root,'scripts','backup-forms.mjs'), ...args], {
      cwd:tmp, env:{...base, NETLIFY_AUTH_TOKEN:token, ...env}, encoding:'utf8', timeout:60000
    });
    assert.equal(r.status === 0, ok, 'Unexpected exit status: ' + r.status + '\n' + r.stdout + '\n' + r.stderr);
    assert.ok(!(r.stdout + r.stderr).includes(token), 'token leaked');
    assert.ok(!(r.stdout + r.stderr).includes('private-sample-value'), 'submission data leaked');
    return r;
  }
  function readOnly(dir) {
    const files = fs.readdirSync(dir);
    assert.equal(files.length, 1);
    return path.join(dir, files[0]);
  }
  function verify(file, d) {
    assert.match(path.basename(file), /20\d\d.*\.json$/);
    assert.equal(fs.statSync(file).mode & 0o077, 0, 'backup file must be private');
    const raw = fs.readFileSync(file,'utf8');
    assert.ok(!raw.includes(token));
    const b = JSON.parse(raw);
    assert.ok(Number.isFinite(Date.parse(b.createdAt)));
    assert.equal(b.siteId, SITE.id);
    assert.equal(b.forms.length, d.forms.length);
    for (const f of d.forms) {
      const got = b.forms.find(x => x.id === f.id);
      assert.ok(got, 'missing form ' + f.id);
      assert.equal(got.name, f.name);
      assert.equal(got.submission_count, f.submission_count);
      for (const state of ['verified','spam']) {
        assert.deepEqual(got[state], d.submissions[f.id][state]);
        assert.equal(got.counts[state], d.submissions[f.id][state].length);
      }
    }
  }

  const out = path.join(tmp,'out');
  const ignored = path.join(tmp,'ignored');
  run([out], {NETLIFY_SITE_ID:SITE.id, BACKUP_DIR:ignored});
  verify(readOnly(out), initial);
  assert.ok(!fs.existsSync(ignored));

  const envOut = path.join(tmp,'env-out');
  run([], {BACKUP_DIR:envOut}); // Discover this repo's site through the Netlify API.
  verify(readOnly(envOut), initial);
  run([], {BACKUP_DIR:envOut, NETLIFY_SITE_ID:SITE.id});
  assert.equal(fs.readdirSync(envOut).length, 2, 'backups must not overwrite each other');

  const failed = path.join(tmp,'failed');
  save({...initial, fail:true});
  run([failed], {NETLIFY_SITE_ID:SITE.id}, false);
  const before = fs.readFileSync(log,'utf8');
  const missing = spawnSync(process.execPath, [path.join(root,'scripts','backup-forms.mjs'), failed], {
    cwd:tmp, env:base, encoding:'utf8', timeout:10000
  });
  assert.notEqual(missing.status, 0);
  assert.equal(fs.readFileSync(log,'utf8'), before);
  assert.ok(!fs.existsSync(failed) || fs.readdirSync(failed).length === 0);

  const requests = fs.readFileSync(log,'utf8').trim().split('\n').map(JSON.parse);
  assert.ok(requests.every(r => r.method === 'GET' && r.host === 'api.netlify.com'));

  assert.equal(spawnSync('git',['check-ignore','-q','backups/example.json'],{cwd:root}).status, 0, 'backups/ must be gitignored');
  assert.ok(fs.existsSync(path.join(root,'docs','BACKUP.md')));
  console.log('PASS: Netlify Forms backup, pagination, verified and spam submissions');
} finally {
  fs.rmSync(tmp,{recursive:true,force:true});
}
