"""Acceptance: feeders and flowers attract the birds that use them.
Run: /workspace/birdn-feedback/venv/bin/python3 tests/feeders_attract.py"""
import pathlib, asyncio, sys, json, time, re
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
U = (ROOT / 'index.html').as_uri()
D = 86400000
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))

STATE = r"""() => {const pos = e => {const m = /translate\(([-\d.]+)[ ,]+([-\d.]+)\)/.exec(e.getAttribute('transform')||''); return m ? [+m[1], +m[2]] : null};
  const f = document.querySelector('.item[aria-label^="Nectar feeder"]');
  const t = [...document.querySelectorAll('#birds .bird')].filter(e => (e.getAttribute('aria-label')||'').startsWith('Tūī'));
  return {feeder: f && pos(f), tuis: t.map(e => ({p: pos(e), flying: e.classList.contains('fly')}))}}"""

async def main():
    src = (ROOT / 'index.html').read_text()
    flowers = re.search(r"\{id:'flowers'.*?art:", src, re.S)
    check('flower patch has a perch spot', bool(flowers and 'perch:' in flowers.group(0)), flowers.group(0)[:200] if flowers else 'no flowers item')

    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        errs = []

        async def setup(items):
            c = await b.new_context(viewport={'width': 390, 'height': 780}); g = await c.new_page()
            g.on('pageerror', lambda e: errs.append(str(e)))
            await g.goto(U, wait_until='domcontentloaded')
            now = int(time.time() * 1000)
            ids = ['fantail', 'tui', 'kereru', 'sparrow', 'goldfinch', 'tauhou']
            store = {'region': 'nz', 'sightings': [{'id': i, 'at': now - D * 3} for i in ids]}
            if items: store['items'] = items
            await g.evaluate("s=>{localStorage.setItem('birdr.v1',s);localStorage.setItem('birdr.welcome','1');localStorage.setItem('birdr.tip','1')}", json.dumps(store))
            await g.reload(wait_until='domcontentloaded')
            for _ in range(5):
                if 'daytime' in await g.inner_text('#time'): break
                await g.click('#time')
            await g.wait_for_timeout(400)
            return c, g

        async def log_tui(g):
            await g.click('#saw')
            await g.fill('#birdSearch', 'Tui')
            await g.wait_for_timeout(300)
            await g.locator('#login [data-b=tui]').first.click()

        # Shop cards
        c, g = await setup(None)
        await g.click('#shopb')
        await g.wait_for_timeout(400)
        cards = await g.evaluate("""() => Object.fromEntries([...document.querySelectorAll('#shopin .good')].map(d => [(d.querySelector('.name')||{}).textContent, d.innerText]))""")
        for name, line in [('Nectar feeder', 'attracts nectar birds'), ('Flower patch', 'attracts nectar birds'), ('Seed table', 'attracts seed eaters')]:
            txt = cards.get(name, '')
            check(f'shop card "{name}" says "{line}"', line in txt.lower(), txt[:200] or 'card not found')
        others = [n for n, t in cards.items() if n not in ('Nectar feeder', 'Flower patch', 'Seed table') and 'attracts' in t.lower()]
        check('other shop cards have no Attracts line', not others, str(others))
        await g.screenshot(path='/workspace/birdn-pr-screenshots/feeders-flowers-attract-birds.png')
        await c.close()

        # Nectar feeder placed, daytime, log Tūī: perches at the feeder within 15 s
        hits = 0
        for run in range(5):
            c, g = await setup([{'i': 'nectar', 'x': 190, 'y': 0, 'on': True}])
            await log_tui(g)
            t0, hit = time.time(), False
            while time.time() - t0 < 15:
                st = await g.evaluate(STATE)
                if st['feeder']:
                    fx, fy = st['feeder'][0], st['feeder'][1] + 62
                    if any(not t['flying'] and abs(t['p'][0] - fx) < 25 and abs(t['p'][1] - fy) < 25 for t in st['tuis']):
                        hit = True; break
                await g.wait_for_timeout(250)
            hits += hit
            print(f'  run {run + 1}: {"at feeder" if hit else "not at feeder"}')
            if hit and run == 0:
                await g.screenshot(path='/workspace/birdn-pr-screenshots/feeders-flowers-attract-birds-garden.png')
            await c.close()
        check(f'nectar feeder placed: Tūī perches at the feeder within 15 s in >= 4 of 5 runs ({hits}/5)', hits >= 4, f'{hits}/5')

        # Without the feeder, logging Tūī still brings a Tūī with no errors
        c, g = await setup(None)
        await log_tui(g)
        await g.wait_for_timeout(6000)
        st = await g.evaluate(STATE)
        check('without the feeder: logged Tūī still visits', len(st['tuis']) >= 1, json.dumps(st))
        await c.close()

        check('no page errors', not errs, str(errs))
        await b.close()
    print(f'{len(passed)} passed, {len(failed)} failed')
    sys.exit(1 if failed else 0)

asyncio.run(main())

