"""Acceptance: with all network blocked, bundled bird calls play, an eBird export imports,
and imported birds persist in localStorage across a reload.
Run: /workspace/birdn-feedback/venv/bin/python3 tests/offline_check.py"""
import pathlib, asyncio, json, re, io, zipfile
from urllib.parse import urlsplit, unquote
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
U = (ROOT / 'index.html').as_uri()
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))

HEADER = 'Submission ID,Common Name,Scientific Name,Taxonomic Order,Count,State/Province,County,Location ID,Location,Latitude,Longitude,Date,Time,Protocol,Observation Details,Checklist Comments'
CSV = HEADER + '\n' + \
    'S1,Tui,Prosthemadera novaeseelandiae,1,1,NZ-AUK,,L1,Park,-36,174,2026-12-30,08:00 AM,Traveling,,\n' + \
    'S1,New Zealand Fantail,Rhipidura fuliginosa,1,1,NZ-AUK,,L1,Park,-36,174,2026-12-30,08:00 AM,Traveling,,\n'

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', args=['--autoplay-policy=no-user-gesture-required'])
        c = await b.new_context(viewport={'width': 390, 'height': 780})
        await c.add_init_script("""(() => {
            const play = HTMLMediaElement.prototype.play;
            window.playedAudio = [];
            HTMLMediaElement.prototype.play = function () {
                window.playedAudio.push(this);
                return play.apply(this, arguments);
            };
        })()""")
        await c.route('**/*', lambda route: route.continue_() if route.request.url.startswith(('file:', 'data:', 'blob:')) else route.abort())
        g = await c.new_page()
        errs = []
        g.on('pageerror', lambda e: errs.append(str(e)))
        await g.goto(U, wait_until='domcontentloaded')
        await c.set_offline(True)
        await g.wait_for_timeout(400)
        if await g.locator('#welcome').is_visible():
            await g.click('#welcomex')
        check('browser is offline', await g.evaluate("!navigator.onLine"))

        await g.click('#saw')
        await g.fill('#birdSearch', 'tui')
        listen = g.locator('#stepbody .match button').filter(has_text=re.compile(r'listen', re.I)).first
        await listen.click()
        await g.wait_for_timeout(600)
        state = await g.evaluate("""() => {
            const a = window.playedAudio[window.playedAudio.length - 1];
            return a ? {src: a.currentSrc || a.src, time: a.currentTime, paused: a.paused, error: a.error && a.error.code} : null;
        }""")
        local = bool(state) and state['src'].startswith('file:')
        src = pathlib.Path(unquote(urlsplit(state['src']).path)) if local else None
        check('Listen plays the bundled Tūī clip offline',
              local and src == ROOT / 'audio' / 'tui.mp3' and src.is_file() and state['time'] > 0 and not state['error'], str(state))
        await g.keyboard.press('Escape')

        clips = sorted((ROOT / 'audio').glob('*.mp3'))
        decoded = await g.evaluate("""async (srcs) => {
            return await Promise.all(srcs.map(src => new Promise(resolve => {
                const a = new Audio();
                const done = ok => { clearTimeout(timer); a.removeAttribute('src'); a.load(); resolve(ok); };
                const timer = setTimeout(() => done(false), 5000);
                a.onloadedmetadata = () => done(a.duration > 0);
                a.onerror = () => done(false);
                a.preload = 'metadata';
                a.src = src;
            })));
        }""", [f'audio/{f.name}' for f in clips])
        check('all bundled audio clips load offline', len(clips) >= 15 and all(decoded),
              str([f.name for f, ok in zip(clips, decoded) if not ok]))

        await g.reload(wait_until='domcontentloaded')
        await g.wait_for_timeout(400)
        await g.click('#bookb')
        before = await g.inner_text('#bookin')
        check('fresh game has no seen birds', 'You have seen 0 of 49 NZ birds' in before, before[:200])
        await g.click('#imp')
        z = io.BytesIO()
        with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as f:
            f.writestr('MyEBirdData.csv', CSV)
        await g.set_input_files('#file', {'name': 'MyEBirdData.zip', 'mimeType': 'application/zip', 'buffer': z.getvalue()})
        await g.locator('#doit').wait_for(state='visible', timeout=5000)
        review = await g.inner_text('#bringin')
        check('eBird zip import finds both birds offline', 'Tūī' in review and 'Pīwakawaka' in review, review)
        await g.click('#doit')
        await g.wait_for_timeout(500)
        saved = json.loads(await g.evaluate("localStorage.getItem('birdr.v1')") or '{}')
        check('import saves both birds to localStorage', set(saved.get('past', {})) == {'tui', 'fantail'}, str(saved))

        await g.reload(wait_until='domcontentloaded')
        await g.wait_for_timeout(500)
        after = json.loads(await g.evaluate("localStorage.getItem('birdr.v1')") or '{}')
        check('localStorage keeps imported birds across reload', after.get('past') == saved.get('past') and bool(after.get('past')), str(after))
        await g.click('#bookb')
        await g.wait_for_timeout(300)
        book = await g.inner_text('#bookin')
        check('Book shows imported birds after reload', 'You have seen 2 of 49 NZ birds' in book, book[:200])
        check('no page errors', not errs, str(errs))
        await b.close()
    print(f'{len(passed)} passed, {len(failed)} failed')
    raise SystemExit(1 if failed else 0)

asyncio.run(main())
