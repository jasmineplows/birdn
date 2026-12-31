"""Acceptance: feedback POSTs to '/' on the website origin (https://birdn.netlify.app) and to
https://birdn.netlify.app/ from any other origin (e.g. the iPhone app, whose origin is capacitor://localhost; Chromium cannot navigate capacitor:// URLs, so other non-site origins stand in).
Run: /workspace/birdn-feedback/venv/bin/python3 tests/feedback_in_app.py"""
import pathlib, asyncio, mimetypes
from urllib.parse import parse_qs, urlsplit
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = 'https://birdn.netlify.app'
TEXT = 'The fantail never lands on the bird bath'
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))

async def run_origin(b, origin):
    g = await (await b.new_context(viewport={'width': 390, 'height': 780})).new_page()
    posts, errs = [], []
    g.on('pageerror', lambda e: errs.append(str(e)))

    async def handle(route):
        req = route.request
        if req.method == 'POST':
            posts.append((req.url, req.post_data or '', req.headers.get('content-type', '')))
            await route.fulfill(status=200, body='ok', headers={'access-control-allow-origin': '*'})
            return
        parts = urlsplit(req.url)
        if f'{parts.scheme}://{parts.netloc}' == origin:
            path = parts.path.lstrip('/') or 'index.html'
            f = ROOT / path
            if f.is_file():
                await route.fulfill(status=200, body=f.read_bytes(),
                                    content_type=mimetypes.guess_type(str(f))[0] or 'application/octet-stream')
            else:
                await route.fulfill(status=404, body='')
            return
        await route.abort()
    await g.route('**/*', handle)
    await g.goto(origin + '/', wait_until='load')
    await g.evaluate("() => localStorage.setItem('birdr.welcome', '1')")
    await g.reload(wait_until='load')
    await g.wait_for_timeout(400)
    await g.click('#btnFeedback')
    await g.wait_for_timeout(300)
    await g.select_option('#fbtype', label='Bug')
    await g.fill('#fbdesc', TEXT)
    await g.click('#fbform button[type=submit]')
    await g.wait_for_timeout(800)
    txt = await g.locator('#fbin').inner_text()
    await g.close()
    return posts, txt, errs

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        want = {'form-name': 'feedback', 'type': 'Bug', 'description': TEXT}
        for origin, expected in ((SITE, SITE + '/'), ('http://localhost:8888', SITE + '/')):
            posts, txt, errs = await run_origin(b, origin)
            check(f'{origin}: feedback sent once', len(posts) == 1, str([u for u, _, _ in posts]))
            if posts:
                url, body, ctype = posts[0]
                check(f'{origin}: POST goes to {expected}', url == expected, url)
                fields = parse_qs(body)
                check(f'{origin}: body is urlencoded with form-name and entered values',
                      ctype.startswith('application/x-www-form-urlencoded') and all(fields.get(k) == [v] for k, v in want.items()),
                      f'{ctype} {fields}')
            check(f'{origin}: shows Thank you!', 'Thank you!' in txt, txt[:120])
            check(f'{origin}: no page errors', not errs, str(errs))
        await b.close()
    print(f'{len(passed)} passed, {len(failed)} failed')
    raise SystemExit(1 if failed else 0)

asyncio.run(main())
