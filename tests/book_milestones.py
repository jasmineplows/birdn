"""Acceptance: Book milestones unlock exclusive decorations.
Run: /workspace/birdn-feedback/venv/bin/python3 tests/book_milestones.py"""
import pathlib, asyncio, sys, json, time
from playwright.async_api import async_playwright

U = (pathlib.Path(__file__).resolve().parent.parent / 'index.html').as_uri()
D = 86400000
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))

async def log_by_search(g, query, name):
    await g.click('#saw')
    await g.wait_for_timeout(150)
    await g.locator('#birdSearch').fill(query)
    await g.wait_for_timeout(150)
    await g.locator('#login .match', has=g.locator('.name', has_text=name)).locator('button', has_text="That's it").first.click()
    await g.wait_for_timeout(500)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        errs = []
        g = await (await b.new_context(viewport={'width': 390, 'height': 780})).new_page()
        g.on('pageerror', lambda e: errs.append(str(e)))
        await g.goto(U, wait_until='domcontentloaded')
        now = int(time.time() * 1000)
        store = {'region': 'nz', 'sightings': [{'id': i, 'at': now - 2 * D} for i in ['fantail', 'tui', 'kereru', 'pukeko']]}
        await g.evaluate("s => { localStorage.setItem('birdr.v1', s); localStorage.setItem('birdr.welcome', '1') }", json.dumps(store))
        await g.reload(wait_until='domcontentloaded')
        await g.wait_for_timeout(500)

        await g.click('#bookb'); await g.wait_for_timeout(300)
        book4 = await g.locator('#bookin').inner_text()
        check('with 4 species: Book mentions the next milestone (5 species)', 'more' in book4.lower() and ('unlock' in book4.lower()), book4[:300])
        await g.click('#shutbook'); await g.wait_for_timeout(200)

        await log_by_search(g, 'ruru', 'Ruru')
        seen_toast = ''
        for _ in range(12):
            t = await g.locator('#toast').inner_text()
            if t:
                seen_toast += ' | ' + t
            await g.wait_for_timeout(400)
        low = seen_toast.lower()
        check('logging the 5th species: a milestone toast appears', 'unlock' in low or 'milestone' in low or 'reward' in low, seen_toast)

        await g.click('#shopb'); await g.wait_for_timeout(400)
        shop = await g.locator('#shopin').inner_text()
        check('shop has a Rewards row', 'reward' in shop.lower(), shop[:600])
        reward_buttons = await g.evaluate("""() => [...document.querySelectorAll('#shopin button')].map(b => ({t: b.innerText.trim(), a: b.getAttribute('aria-label') || '', d: b.disabled}))""")
        free = [x for x in reward_buttons if x['t'] in ('0', 'Free') or 'free' in x['a'].lower() or ' 0 seeds' in x['a'] or 'for 0' in x['a']]
        placed_note = 'in your garden' in shop.lower()
        check('first reward item is owned or placeable at cost 0', bool(free) or placed_note or 'put back out' in shop.lower(), str(reward_buttons))
        await g.screenshot(path='/workspace/birdn-pr-screenshots/book-milestone-decorations.png')
        await g.click('#shutshop'); await g.wait_for_timeout(200)

        await g.click('#bookb'); await g.wait_for_timeout(300)
        book5 = await g.locator('#bookin').inner_text()
        check('with 5 species: Book header shows the next milestone and species still needed', '5 more' in book5.lower() and 'unlock' in book5.lower(), book5[:300])
        await g.click('#shutbook'); await g.wait_for_timeout(200)

        await g.reload(wait_until='domcontentloaded')
        await g.wait_for_timeout(1500)
        toast_after = await g.locator('#toast').inner_text()
        check('reload: milestone toast does not repeat', 'unlock' not in toast_after.lower() and 'milestone' not in toast_after.lower(), toast_after)
        await g.click('#shopb'); await g.wait_for_timeout(400)
        shop2 = await g.locator('#shopin').inner_text()
        check('reload: reward unlock survives', 'reward' in shop2.lower(), shop2[:600])
        await g.click('#shutshop'); await g.wait_for_timeout(200)

        # remove a sighting so the count drops below 5
        await g.click('#bookb'); await g.wait_for_timeout(300)
        await g.locator('#bookin .tile[data-c="ruru"]').click(); await g.wait_for_timeout(300)
        if await g.locator('#undo').count():
            await g.click('#undo'); await g.wait_for_timeout(500)
        saved = await g.evaluate("JSON.parse(localStorage.getItem('birdr.v1')).sightings.map(s => s.id)")
        check('removed the Ruru sighting', 'ruru' not in saved, str(saved))
        if await g.evaluate("document.getElementById('card').open"):
            await g.click('#shut')
        if await g.evaluate("document.getElementById('book').open"):
            await g.click('#shutbook')
        await g.wait_for_timeout(200)
        await g.click('#shopb'); await g.wait_for_timeout(300)
        await g.click('#shutshop'); await g.wait_for_timeout(200)
        await g.click('#bookb'); await g.wait_for_timeout(300)
        await g.reload(wait_until='domcontentloaded'); await g.wait_for_timeout(500)
        check('dropping below the threshold does not crash (no page errors)', not errs, str(errs))
        await b.close()
    print(f'{len(passed)} passed, {len(failed)} failed')
    sys.exit(1 if failed else 0)

asyncio.run(main())
