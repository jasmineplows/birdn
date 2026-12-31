"""Acceptance: Netlify allows feedback POSTs and OPTIONS preflights from the Capacitor
app origins capacitor://localhost and http://localhost.
Run: /workspace/birdn-feedback/venv/bin/python3 tests/feedback_cors.py"""
import pathlib, asyncio, re, json
from urllib.parse import urlsplit
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = 'https://birdn.netlify.app'
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))

def load_headers():
    rules, path = {}, None
    f = ROOT / '_headers'
    if f.exists():
        for line in f.read_text().splitlines():
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            if not line[0].isspace():
                path = line.strip()
                rules.setdefault(path, {})
            elif path and ':' in line:
                k, v = line.strip().split(':', 1)
                rules[path][k.strip().lower()] = v.strip()
    return rules

async def submit(b, origin):
    c = await b.new_context(viewport={'width': 390, 'height': 780})
    g = await c.new_page()
    posts = []
    host = 'http://localhost:8888' if origin.startswith('capacitor:') else origin

    async def handle(route):
        req = route.request
        if req.method == 'POST':
            posts.append(req.url)
            await route.fulfill(status=200, body='ok', headers={'access-control-allow-origin': '*'})
            return
        parts = urlsplit(req.url)
        if f'{parts.scheme}://{parts.netloc}' == host and parts.path in ('/', '/index.html'):
            html = (ROOT / 'index.html').read_text()
            if host != origin:
                # Chromium cannot open capacitor:// URLs; emulate that origin in the served page.
                start = html.index('<script>') + len('<script>')
                end = html.rindex("</scr" + "ipt>")
                body = re.sub(r'\bwindow\.location\b|\blocation\b', 'testLocation', html[start:end])
                fake = 'const testLocation=new URL(' + json.dumps(origin + '/') + ');'
                html = html[:start] + fake + body + html[end:]
            await route.fulfill(status=200, body=html, content_type='text/html')
            return
        await route.abort()

    await g.route('**/*', handle)
    errs = []
    g.on('pageerror', lambda e: errs.append(str(e)))
    await g.goto(host + '/', wait_until='domcontentloaded')
    await g.evaluate("() => { document.getElementById('welcome').hidden = true; }")
    await g.click('#btnFeedback')
    await g.fill('#fbdesc', 'CORS check')
    await g.click('#fbform button[type=submit]')
    await g.wait_for_timeout(500)
    text = await g.locator('#fbin').inner_text()
    await c.close()
    return posts, text, errs

async def main():
    rules = load_headers()
    check('_headers exists', bool(rules))
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        for origin in ('capacitor://localhost', 'http://localhost'):
            posts, text, errs = await submit(b, origin)
            check(f'{origin}: feedback form sends once', len(posts) == 1 and 'Thank you!' in text and not errs,
                  str((posts, text[:100], errs)))
            if not posts:
                continue
            u = urlsplit(posts[0])
            check(f'{origin}: posts to the Netlify site', f'{u.scheme}://{u.netloc}' == 'https://birdn.netlify.app', posts[0])
            h = dict(rules.get('/*', {}))
            h.update(rules.get(u.path, {}))
            check(f'{origin}: endpoint allows this origin', h.get('access-control-allow-origin') == origin, str(h))
            methods = [x.strip().upper() for x in h.get('access-control-allow-methods', '').split(',')]
            allowed = [x.strip().lower() for x in h.get('access-control-allow-headers', '').split(',')]
            check(f'{origin}: preflight allows POST and Content-Type', 'POST' in methods and 'content-type' in allowed, str(h))
        await b.close()
    values = [h.get('access-control-allow-origin') for h in rules.values() if 'access-control-allow-origin' in h]
    check('no wildcard CORS origin', bool(values) and '*' not in values, str(values))
    print(f'{len(passed)} passed, {len(failed)} failed')
    raise SystemExit(1 if failed else 0)

asyncio.run(main())

