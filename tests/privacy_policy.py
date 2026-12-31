#!/usr/bin/env python3
"""Acceptance check for the privacy policy page (job/privacy-policy)."""
import asyncio, pathlib, re, subprocess, sys, threading, functools, http.server

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = ROOT / 'privacy.html'
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f' ({detail})' if detail and not ok else ''))

check('index.html unchanged from main', subprocess.run(['git', 'diff', 'origin/main', '--', 'index.html'], cwd=ROOT, capture_output=True, text=True).stdout.strip() == '')
check('privacy.html exists', PAGE.exists())
html = PAGE.read_text() if PAGE.exists() else ''
text = re.sub(r'<[^>]+>', ' ', re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', html, flags=re.S))
low = ' '.join(text.lower().split())

for label, pat in [
    ('title mentions privacy', r'privacy'),
    ('effective date', r'effective[^.]{0,40}(20\d\d|\d{1,2} \w+ 20\d\d)'),
    ('saved on the device (localStorage)', r'(device|browser)'),
    ('mentions local storage or saving on device', r'stor|sav'),
    ('eBird import stays on device', r'ebird'),
    ('feedback form', r'feedback'),
    ('Netlify named', r'netlify'),
    ('Google Fonts named', r'google fonts'),
    ('no ads', r'no ads|not show ads|no advertising|don.t show ads'),
    ('no tracking', r'no track|don.t track|not track|no analytics'),
    ('no accounts', r'no account|don.t need an account|without an account|no sign'),
    ('children / kids', r'child|kids'),
    ('contact through the feedback form', r'feedback form'),
]:
    check(label, re.search(pat, low) is not None)

check('no email address (contact is the feedback form)', not re.search(r'[\w.+-]+@[\w-]+\.[\w.]+', text))
check('no personal name', 'jasmine' not in low and 'plows' not in low)
check('no external resources loaded by the page', not re.search(r'(src|href)=["\']https?://', html))
check('viewport set for phones', 'name="viewport"' in html)
check('Birdn colours used', '#62bfe8' in html.lower() or '#17463d' in html.lower())

async def browser():
    from playwright.async_api import async_playwright
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        g = await b.new_page(viewport={'width': 390, 'height': 780})
        errs, ext = [], []
        g.on('pageerror', lambda e: errs.append(str(e)))
        g.on('request', lambda r: ext.append(r.url) if not r.url.startswith(f'http://127.0.0.1:{port}') else None)
        resp = await g.goto(f'http://127.0.0.1:{port}/privacy.html')
        check('/privacy.html returns 200', resp is not None and resp.status == 200)
        check('no page errors', not errs, str(errs))
        check('no outside requests', not ext, str(ext))
        sw = await g.evaluate('document.documentElement.scrollWidth')
        check('fits 390px wide phone without sideways scroll', sw <= 390, str(sw))
        h1 = await g.locator('h1').count()
        check('has an h1 heading', h1 >= 1)
        out = pathlib.Path('/workspace/birdn-pr-screenshots/privacy-policy.png')
        out.parent.mkdir(parents=True, exist_ok=True)
        await g.screenshot(path=str(out), full_page=True)
        await b.close()
    srv.shutdown()

if PAGE.exists():
    asyncio.run(browser())

print(f'\n{len(passed)} passed, {len(failed)} failed')
sys.exit(1 if failed else 0)
