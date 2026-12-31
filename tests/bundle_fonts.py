"""Acceptance: Fredoka and Nunito are bundled locally (woff2 + OFL licence), no Google Fonts request,
and the fonts render with all external requests blocked.
Run: /workspace/birdn-feedback/venv/bin/python3 tests/bundle_fonts.py"""
import pathlib, asyncio
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
U = (ROOT / 'index.html').as_uri()
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))

async def main():
    html = (ROOT / 'index.html').read_text()
    check('index.html has no fonts.googleapis.com or fonts.gstatic.com reference',
          'fonts.googleapis.com' not in html and 'fonts.gstatic.com' not in html)
    fonts_dir = ROOT / 'fonts'
    woff2 = sorted(fonts_dir.glob('*.woff2')) if fonts_dir.is_dir() else []
    check('fonts/ has local woff2 files', len(woff2) >= 2, str([p.name for p in woff2]))
    check('woff2 files are real woff2', all(p.read_bytes()[:4] == b'wOF2' for p in woff2), str([p.name for p in woff2]))
    licences = [p for p in fonts_dir.glob('*') if 'ofl' in p.name.lower() or 'licen' in p.name.lower()] if fonts_dir.is_dir() else []
    check('fonts/ includes the OFL licence', any('SIL OPEN FONT LICENSE' in p.read_text(errors='ignore').upper() for p in licences),
          str([p.name for p in licences]))

    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        g = await (await b.new_context(viewport={'width': 390, 'height': 780})).new_page()
        external, google, errs = [], [], []
        g.on('pageerror', lambda e: errs.append(str(e)))

        async def block(route):
            url = route.request.url
            if url.startswith('file:'):
                await route.continue_()
            else:
                external.append(url)
                if 'fonts.googleapis.com' in url or 'fonts.gstatic.com' in url:
                    google.append(url)
                await route.abort()
        await g.route('**/*', block)
        await g.goto(U, wait_until='load')
        await g.evaluate('document.fonts.ready')
        await g.wait_for_timeout(500)

        check('no requests to fonts.googleapis.com / fonts.gstatic.com', not google, str(google))
        check('no external requests at all', not external, str(external))
        fam = await g.evaluate("""() => ({h1: getComputedStyle(document.querySelector('h1')).fontFamily,
            body: getComputedStyle(document.body).fontFamily})""")
        check('h1 computed font-family starts with Fredoka', fam['h1'].replace('"', '').startswith('Fredoka'), fam['h1'])
        check('body computed font-family starts with Nunito', fam['body'].replace('"', '').startswith('Nunito'), fam['body'])
        loaded = await g.evaluate("""() => [...document.fonts].map(f => ({family: f.family.replace(/["']/g, ''), weight: f.weight, status: f.status}))""")
        for family in ('Fredoka', 'Nunito'):
            faces = [f for f in loaded if f['family'] == family]
            check(f'{family} has a loaded @font-face offline', any(f['status'] == 'loaded' for f in faces), str(faces))
        checks = await g.evaluate("""() => ({fredoka: document.fonts.check('600 19px Fredoka'), nunito: document.fonts.check('500 16px Nunito'),
            nunito700: document.fonts.check('700 16px Nunito')})""")
        check('document.fonts.check passes for Fredoka 600, Nunito 500 and 700', all(checks.values()), str(checks))
        check('no page errors', not errs, str(errs))
        await b.close()
    print(f'{len(passed)} passed, {len(failed)} failed')
    raise SystemExit(1 if failed else 0)

asyncio.run(main())
