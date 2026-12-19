"""Search a bird by name inside "I saw a bird". Run: /workspace/birdn-feedback/venv/bin/python3 tests/search_by_name.py"""
import pathlib, asyncio, json
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
U = (ROOT / 'index.html').as_uri()
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        errs = []

        async def page(w=390, h=844, region=None):
            g = await (await b.new_context(viewport={'width': w, 'height': h})).new_page()
            g.on('pageerror', lambda e: errs.append(str(e)))
            await g.goto(U, wait_until='domcontentloaded')
            await g.wait_for_timeout(400)
            if region:
                await g.locator('#countrySelect').select_option('us')
                await g.locator('#usRegionSelect').select_option(region)
                await g.wait_for_timeout(200)
            return g

        async def open_saw(g):
            await g.click('#saw')
            await g.wait_for_timeout(150)

        async def search_visible(g):
            s = g.locator('#birdSearch')
            return await s.count() == 1 and await s.is_visible()

        async def type_search(g, text):
            if not await search_visible(g):
                return False
            await g.locator('#birdSearch').fill(text)
            await g.wait_for_timeout(150)
            return True

        async def result_names(g):
            return await g.evaluate("""() => [...document.querySelectorAll('#login .match .name')].map(e => e.textContent.trim())""")

        async def overflow(g):
            return await g.evaluate("() => { const d = document.getElementById('log'); return d.scrollWidth > d.clientWidth + 1 || document.documentElement.scrollWidth > innerWidth + 1 }")

        # 1. Visible on phone and desktop, accessible
        for w, h, label in ((390, 844, 'phone'), (1280, 800, 'desktop')):
            g = await page(w, h)
            await open_saw(g)
            check(f'#birdSearch visible when "I saw a bird" opens ({label})', await search_visible(g))
            if await search_visible(g):
                aria = await g.get_attribute('#birdSearch', 'aria-label')
                check(f'#birdSearch has an aria-label ({label})', bool(aria and aria.strip()), str(aria))
            opts = g.locator('#login .opts button')
            check(f'normal clue options shown with empty search ({label})', await opts.count() > 0)
            check(f'no horizontal overflow in dialog ({label})', not await overflow(g))
            await g.close()

        # 2. New Zealand searches
        g = await page()
        await open_saw(g)
        await type_search(g, 'tui')
        names = await result_names(g)
        check('NZ: "tui" finds Tūī', 'Tūī' in names, str(names))
        check('NZ: Tūī search result shows bird art', await g.locator('#login .match svg').count() > 0)
        check('NZ: Tūī search result has a "That\'s it" button',
              await g.locator('#login .match button', has_text="That's it").count() > 0)
        check('NZ: clue options hidden while searching', await g.locator('#login .opts button').count() == 0)
        check('NZ: no horizontal overflow while showing results', not await overflow(g))

        await type_search(g, 'TŪĪ')
        check('NZ: uppercase "TŪĪ" finds Tūī', 'Tūī' in await result_names(g), str(await result_names(g)))
        await type_search(g, 'fantail')
        check('NZ: "fantail" finds Pīwakawaka', 'Pīwakawaka' in await result_names(g), str(await result_names(g)))
        await type_search(g, 'piwakawaka')
        check('NZ: "piwakawaka" finds Pīwakawaka', 'Pīwakawaka' in await result_names(g), str(await result_names(g)))
        await type_search(g, 'robin')
        check('NZ: "robin" finds Toutouwai', 'Toutouwai' in await result_names(g), str(await result_names(g)))
        await type_search(g, 'prosthemadera')
        check('NZ: scientific name "prosthemadera" finds Tūī', 'Tūī' in await result_names(g), str(await result_names(g)))
        await type_search(g, 'zzzzq')
        empty = await g.locator('#log').inner_text()
        check('NZ: no match shows a helpful empty-state message', 'No matching birds' in empty, empty[:200])

        # clear restores clue flow
        await type_search(g, '')
        check('NZ: clearing search restores step-1 clue question', 'How big was it?' in await g.locator('#log').inner_text())
        check('NZ: clearing search restores clue options', await g.locator('#login .opts button').count() >= 4)
        await type_search(g, 'tui')
        await g.evaluate("document.getElementById('log').close()")
        await g.wait_for_timeout(150)
        await open_saw(g)
        val = await g.input_value('#birdSearch') if await search_visible(g) else None
        check('NZ: reopening "I saw a bird" starts with an empty search', val == '', repr(val))
        check('NZ: reopening shows the normal clue options', await g.locator('#login .opts button').count() >= 4)

        # log Tūī via search
        check('NZ: welcome card visible before first bird', await g.locator('#welcome').is_visible())
        seeds_before = await g.locator('#seeds').inner_text()
        await type_search(g, 'tui')
        btn = g.locator('#login .match', has=g.locator('.name', has_text='Tūī')).locator('button', has_text="That's it")
        if await btn.count():
            await btn.first.click()
            await g.wait_for_timeout(800)
        saved = await g.evaluate("JSON.parse(localStorage.getItem('birdr.v1') || '{}')")
        check('NZ: logging Tūī via search saves the sighting', any(s['id'] == 'tui' for s in saved.get('sightings', [])), str(saved.get('sightings')))
        check('NZ: logging Tūī via search awards seeds', (await g.locator('#seeds').inner_text()) != seeds_before)
        check('NZ: logging Tūī via search closes the dialog', not await g.evaluate("document.getElementById('log').open"))
        check('NZ: logging Tūī via search hides #welcome', not await g.locator('#welcome').is_visible())
        toast = await g.locator('#toast').inner_text()
        check('NZ: logging Tūī via search shows the welcome toast', 'Tūī' in toast, toast)
        await g.close()

        # 3. US West
        g = await page(region='us-west')
        await open_saw(g)
        check('US West: #birdSearch visible', await search_visible(g))
        await type_search(g, 'anna')
        names = await result_names(g)
        check('US West: "anna" finds Anna\'s Hummingbird', "Anna's Hummingbird" in names, str(names))
        await type_search(g, 'humming')
        check('US West: "humming" finds Anna\'s Hummingbird', "Anna's Hummingbird" in await result_names(g), str(await result_names(g)))
        await type_search(g, 'robin')
        check('US West: "robin" finds American Robin', 'American Robin' in await result_names(g), str(await result_names(g)))
        await type_search(g, 'tui')
        names = await result_names(g)
        empty = await g.locator('#log').inner_text()
        check('US West: "tui" finds no Tūī', 'Tūī' not in names, str(names))
        check('US West: "tui" shows the empty-state message', 'No matching birds' in empty and 'Western US' in empty, empty[:200])

        seeds_before = await g.locator('#seeds').inner_text()
        await type_search(g, 'anna')
        btn = g.locator('#login .match', has=g.locator('.name', has_text="Anna's Hummingbird")).locator('button', has_text="That's it")
        if await btn.count():
            await btn.first.click()
            await g.wait_for_timeout(800)
        saved = await g.evaluate("JSON.parse(localStorage.getItem('birdr.v1') || '{}')")
        check('US West: logging Anna\'s Hummingbird via search saves the sighting',
              any(s['id'] == 'annashummingbird' for s in saved.get('sightings', [])), str(saved.get('sightings')))
        check('US West: logging via search keeps region', saved.get('region') == 'us-west', str(saved.get('region')))
        check('US West: logging via search awards seeds', (await g.locator('#seeds').inner_text()) != seeds_before)
        check('US West: logging via search closes the dialog', not await g.evaluate("document.getElementById('log').open"))
        check('US West: logging via search hides #welcome', not await g.locator('#welcome').is_visible())
        await g.close()

        check('zero page errors', not errs, '; '.join(errs))
        await b.close()

asyncio.run(main())
print(f'\n{len(passed)} passed, {len(failed)} failed')
raise SystemExit(1 if failed else 0)
