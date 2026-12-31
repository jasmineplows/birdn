"""Acceptance: seed counter stays visible after earning seeds. Run: /workspace/birdn-feedback/venv/bin/python3 tests/seed_counter_opacity.py"""
import pathlib, asyncio, sys, re
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
U = (ROOT / 'index.html').as_uri()
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))

async def log_by_search(g, query, name):
    await g.click('#saw')
    await g.wait_for_timeout(150)
    await g.locator('#birdSearch').fill(query)
    await g.wait_for_timeout(150)
    btn = g.locator('#login .match', has=g.locator('.name', has_text=name)).locator('button', has_text="That's it")
    await btn.first.click()
    await g.wait_for_timeout(1000)

async def seeds_state(g):
    return await g.evaluate("""() => { const e = document.getElementById('seeds'); const cs = getComputedStyle(e);
        return {opacity: cs.opacity, text: e.textContent.trim(), cls: e.className} }""")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        errs = []
        g = await (await b.new_context(viewport={'width': 390, 'height': 780})).new_page()
        g.on('pageerror', lambda e: errs.append(str(e)))
        await g.goto(U, wait_until='domcontentloaded')
        await g.wait_for_timeout(400)
        s = await seeds_state(g)
        check('fresh session: #seeds visible at start', s['opacity'] == '1', str(s))

        await log_by_search(g, 'tui', 'Tūī')
        s = await seeds_state(g)
        check('after logging Tūī: #seeds computed opacity is 1', s['opacity'] == '1', str(s))
        check('after logging Tūī: #seeds shows 40', '40' in s['text'], str(s))
        check('after logging Tūī: #seeds does not carry the wing class "up"', 'up' not in s['cls'].split(), str(s))

        src = (ROOT / 'index.html').read_text()
        bump = re.search(r'#seeds\.(\w+)\{animation:pop', src)
        check('seed bump pop animation still defined on #seeds', bool(bump), 'no #seeds.<class>{animation:pop rule')
        if bump:
            check('seed bump class is not the wing class "up"', bump.group(1) != 'up', bump.group(0))

        await log_by_search(g, 'fantail', 'Pīwakawaka')
        await log_by_search(g, 'kereru', 'Kererū')
        s = await seeds_state(g)
        check('after three new species: #seeds computed opacity is 1', s['opacity'] == '1', str(s))
        check('after three new species: #seeds shows running total 140', '140' in s['text'], str(s))
        check('no page errors', not errs, str(errs))
        await b.close()
    print(f'{len(passed)} passed, {len(failed)} failed')
    sys.exit(1 if failed else 0)

asyncio.run(main())
