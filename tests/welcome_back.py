"""Acceptance: cosy welcome-back card on the first open of a new calendar day.
Run: /workspace/birdn-feedback/venv/bin/python3 tests/welcome_back.py"""
import pathlib, asyncio, sys, json, time, re
from playwright.async_api import async_playwright

U = (pathlib.Path(__file__).resolve().parent.parent / 'index.html').as_uri()
D = 86400000
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))

async def visible_text(g):
    return await g.evaluate("""() => [...document.body.querySelectorAll('*')].filter(e => {
        if (!e.offsetParent && getComputedStyle(e).position !== 'fixed') return false;
        if (e.children.length) return false;
        return (e.textContent || '').trim();
      }).map(e => e.textContent.trim()).join(' | ') + ' || ' + [...document.querySelectorAll('dialog[open]')].map(d => d.innerText).join(' | ')""")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        errs = []

        async def fresh():
            g = await (await b.new_context(viewport={'width': 390, 'height': 780})).new_page()
            g.on('pageerror', lambda e: errs.append(str(e)))
            return g

        # Brand-new player
        g = await fresh()
        await g.goto(U, wait_until='domcontentloaded')
        await g.wait_for_timeout(800)
        txt = await visible_text(g)
        check('brand-new player: first-visit welcome card is shown', await g.locator('#welcome').is_visible())
        check('brand-new player: no welcome-back card', 'welcome back' not in txt.lower() and 'in the garden' not in txt.lower(), txt[:500])
        await g.reload(wait_until='domcontentloaded')
        await g.wait_for_timeout(800)
        txt = await visible_text(g)
        check('brand-new player after reload: still no welcome-back card', 'welcome back' not in txt.lower() and 'day ' not in txt.lower(), txt[:500])
        await g.close()

        # Returning player whose sightings are from yesterday
        g = await fresh()
        await g.goto(U, wait_until='domcontentloaded')
        now = int(time.time() * 1000)
        store = {'region': 'nz', 'sightings': [{'id': 'tui', 'at': now - D, 'v': 40}, {'id': 'kiwi', 'at': now - D, 'v': 120}]}
        await g.evaluate("s => { localStorage.setItem('birdr.v1', s); localStorage.setItem('birdr.welcome', '1') }", json.dumps(store))
        await g.reload(wait_until='domcontentloaded')
        await g.wait_for_timeout(1000)
        txt = await visible_text(g)
        low = txt.lower()
        check('returning next day: welcome-back card/toast appears', 'welcome back' in low, txt[:700])
        named = ('tūī' in low and '+10' in txt) or ('kiwi' in low and '+30' in txt)
        check('returning next day: names a logged bird with its quarter-value bonus (Tūī +10 or Kiwi +30)', named, txt[:700])
        check('returning next day: shows the visit-day count ("Day N in the garden")', re.search(r'day \d+ in the garden', low) is not None, txt[:700])
        await g.screenshot(path='/workspace/birdn-pr-screenshots/cosy-welcome-back-card.png')

        await g.reload(wait_until='domcontentloaded')
        await g.wait_for_timeout(1000)
        txt2 = await visible_text(g)
        check('same day reload: welcome-back does not show again', 'welcome back' not in txt2.lower(), txt2[:700])
        check('no page errors', not errs, str(errs))
        await b.close()
    print(f'{len(passed)} passed, {len(failed)} failed')
    sys.exit(1 if failed else 0)

asyncio.run(main())
