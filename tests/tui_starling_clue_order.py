"""Acceptance: Tūī clue path ranks Tūī first, and "Best match" only on a clear win.
Run: /workspace/birdn-feedback/venv/bin/python3 tests/tui_starling_clue_order.py"""
import pathlib, asyncio, sys
from playwright.async_api import async_playwright

U = (pathlib.Path(__file__).resolve().parent.parent / 'index.html').as_uri()
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))

async def answer(g, size, colours, where, doing):
    """Each arg is an option index, or None for 'Not sure'. colours is a list of indices."""
    await g.click('#saw')
    await g.wait_for_timeout(150)
    async def pick(i):
        if i is None:
            await g.click('#unsure')
        else:
            await g.locator(f'#o{i}').click()
        await g.wait_for_timeout(120)
    await pick(size)
    if colours:
        for c in colours:
            await g.locator(f'#o{c}').click()
            await g.wait_for_timeout(120)
        await g.click('#next')
    else:
        await g.click('#unsure')
    await g.wait_for_timeout(120)
    await pick(where)
    await pick(doing)
    await g.wait_for_timeout(200)

async def cards(g):
    return await g.evaluate("""() => [...document.querySelectorAll('#login .match')].map(m => ({
        name: m.querySelector('.name')?.textContent.trim(), text: m.innerText }))""")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        errs = []
        async def fresh():
            g = await (await b.new_context(viewport={'width': 390, 'height': 780})).new_page()
            g.on('pageerror', lambda e: errs.append(str(e)))
            await g.goto(U, wait_until='domcontentloaded')
            await g.wait_for_timeout(400)
            return g

        # Blackbird / Black + Green / Garden / Feeding on flowers
        g = await fresh()
        await answer(g, 1, [0, 4], 0, 2)
        c = await cards(g)
        names = [x['name'] for x in c]
        check('flower path: first match card is Tūī', names[:1] == ['Tūī'], str(names))
        await g.close()

        # Same path with "Walking or hopping on the ground"
        g = await fresh()
        await answer(g, 1, [0, 4], 0, 0)
        c = await cards(g)
        names = [x['name'] for x in c]
        check('ground path: Starling still listed in the matches', 'Starling' in names, str(names))
        await g.close()

        # Clear win: Blackbird / Blue + Yellow / Water or coast / Perched still (Kōtare well ahead)
        g = await fresh()
        await answer(g, 1, [5, 7], 3, 3)
        c = await cards(g)
        names = [x['name'] for x in c]
        labels = [i for i, x in enumerate(c) if 'best match' in x['text'].lower()]
        check('clear win: at least two match cards', len(c) >= 2, str(names))
        check('clear win: "Best match" label on the first card', labels == [0], f'names={names} labelled={labels} texts={[x["text"] for x in c]}')
        await g.close()

        # Tie: Sparrow / Not sure / Garden / Flitting about (Pīwakawaka and Tauhou tie)
        g = await fresh()
        await answer(g, 0, [], 0, 1)
        c = await cards(g)
        names = [x['name'] for x in c]
        labels = [i for i, x in enumerate(c) if 'best match' in x['text'].lower()]
        check('tie: at least two match cards', len(c) >= 2, str(names))
        check('tie: no "Best match" label when the top cards are close', labels == [], f'names={names} labelled={labels}')
        await g.close()

        check('no page errors', not errs, str(errs))
        await b.close()
    print(f'{len(passed)} passed, {len(failed)} failed')
    sys.exit(1 if failed else 0)

asyncio.run(main())
