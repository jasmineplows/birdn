import pathlib, asyncio, re
from playwright.async_api import async_playwright

U = (pathlib.Path(__file__).resolve().parent.parent / 'index.html').as_uri()
SRC = (pathlib.Path(__file__).resolve().parent.parent / 'index.html').read_text()
C = ['black', 'white', 'grey', 'brown', 'green', 'blue', 'orange', 'yellow']
W = ['garden', 'bush', 'open', 'water', 'air']
DO = ['ground', 'flit', 'flower', 'perch', 'swim', 'fly']
BUTTONS = ('#saw', '#bookb', '#shopb', '#btnFeedback', '#btnHow')
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f' ({detail})' if detail and not ok else ''))

def overlap(a, b):
    return a and b and a['x'] < b['x'] + b['width'] and b['x'] < a['x'] + a['width'] and a['y'] < b['y'] + b['height'] and b['y'] < a['y'] + a['height']

def weights():
    block = re.search(r'const CLUES=\[(.*?)\}\];', SRC, re.S).group(1)
    return {k: float(w) for k, w in re.findall(r"key:'(\w+)'.*?w:([\d.]+)", block)}

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        errs = []

        async def page(w, h):
            g = await (await b.new_context(viewport={'width': w, 'height': h})).new_page()
            g.on('pageerror', lambda e: errs.append(str(e)))
            await g.goto(U, wait_until='domcontentloaded')
            await g.wait_for_timeout(400)
            return g

        async def clues(g, a):
            await g.click('#saw')
            for k, v in zip('scwd', a):
                if v is None:
                    await g.evaluate("document.getElementById('unsure').click()")
                    continue
                ids = [v] if k == 's' else [C.index(x) for x in v] if k == 'c' else [(W if k == 'w' else DO).index(v)]
                for i in ids:
                    await g.evaluate(f"document.getElementById('o{i}').click()")
                if k == 'c':
                    await g.evaluate("document.getElementById('next').click()")
            r = await g.locator('.match .name').all_inner_texts()
            await g.evaluate("document.getElementById('log').close()")
            return r

        # 1. black + white in the garden finds Tūī in the top 3
        g = await page(390, 844)
        cases = [(None, ['black', 'white'], 'garden', None)]
        cases += [(s, ['black', 'white'], 'garden', None) for s in range(4)]
        cases += [(None, ['black', 'white'], 'garden', d) for d in DO]
        cases += [(s, ['black', 'white'], 'garden', d) for s in range(4) for d in DO]
        cases += [(s, ['white', 'black'], 'garden', d) for s in (None, 0, 2) for d in (None, 'perch')]
        for a in cases:
            r = await clues(g, a)
            check(f'black+white garden size={a[0]} doing={a[3]} colours={"+".join(a[1])} -> Tūī in top 3', 'Tūī' in r, str(r))

        w = weights()
        check('colour weight is bigger than size weight', w['colours'] > w['size'], str(w))
        check('colour weight is bigger than place weight', w['colours'] > w['where'], str(w))
        check('colour weight is bigger than behaviour weight', w['colours'] > w['doing'], str(w))
        check('colour outweighs place and behaviour together', w['colours'] > w['where'] + w['doing'], str(w))

        # colour beats wrong size/place/behaviour: right colours, everything else off by one for the fantail
        r = await clues(g, (1, ['brown', 'orange'], 'water', 'perch'))
        check('fantail colours with wrong size/place/behaviour still show Pīwakawaka in top 3', 'Pīwakawaka' in r, str(r))

        # 2. Feedback button near the bottom
        for vw, vh in ((390, 844), (1280, 800)):
            g = await page(vw, vh)
            btn = g.locator('#btnFeedback')
            vis = await btn.count() > 0 and await btn.is_visible()
            check(f'{vw}x{vh} Feedback visible', vis)
            if not vis:
                continue
            box = await btn.bounding_box()
            check(f'{vw}x{vh} Feedback is in the bottom third', box['y'] >= vh * 2 / 3, f"top {box['y']:.0f} of {vh}")
            check(f'{vw}x{vh} Feedback inside viewport', box['x'] >= 0 and box['y'] >= 0 and box['x'] + box['width'] <= vw and box['y'] + box['height'] <= vh, str(box))
            await g.click('#shopb')
            await g.click('#arr')
            await g.wait_for_timeout(300)
            check(f'{vw}x{vh} Feedback hidden while arranging the garden', not await btn.is_visible())
            await g.click('#done')
            await g.wait_for_timeout(300)
            check(f'{vw}x{vh} Feedback back after Done', await btn.is_visible())
            try:
                await btn.click(timeout=3000)
                await g.wait_for_timeout(300)
                opened = await g.evaluate("() => { const d = document.getElementById('fb'); return !!d && d.open }")
                check(f'{vw}x{vh} Feedback click opens the feedback form', opened)
            except Exception as e:
                check(f'{vw}x{vh} Feedback click opens the feedback form', False, str(e)[:120])

        # 3. bottom buttons: no overlap, clear of the bottom-right 80x80 Netlify badge corner
        for vw, vh in ((390, 844), (360, 740), (1280, 800)):
            g = await page(vw, vh)
            boxes = {}
            for sel in BUTTONS:
                o = g.locator(sel)
                if await o.count() and await o.is_visible():
                    boxes[sel] = await o.bounding_box()
            check(f'{vw}x{vh} all four buttons visible', len(boxes) == len(BUTTONS), str(sorted(boxes)))
            hits = [f'{x}&{y}' for i, x in enumerate(boxes) for y in list(boxes)[i + 1:] if overlap(boxes[x], boxes[y])]
            check(f'{vw}x{vh} buttons do not overlap', not hits, str(hits))
            badge = {'x': vw - 80, 'y': vh - 80, 'width': 80, 'height': 80}
            covered = [s for s, bx in boxes.items() if overlap(bx, badge)]
            check(f'{vw}x{vh} no button in the bottom-right 80x80 corner', not covered, str(covered))
            shop = boxes.get('#shopb')
            check(f'{vw}x{vh} Shop not in the bottom-right corner', shop is not None and shop['x'] + shop['width'] <= vw - 80 or (shop is not None and shop['y'] + shop['height'] <= vh - 80), str(shop))

        # 4. first-visit welcome guidance (#welcome) and How to play (#btnHow)
        async def welcome_visible(g):
            w = g.locator('#welcome')
            return await w.count() > 0 and await w.is_visible()

        async def top_at(g, sel):
            return await g.evaluate("""sel => { const e = document.querySelector(sel); if (!e) return null; const r = e.getBoundingClientRect();
                const t = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return t && (t === e || e.contains(t)) ? sel : (t ? (t.id || t.tagName) : null) }""", sel)

        async def log_tui(g):
            await g.click('#saw')
            for k, v in zip('scwd', (1, ['black', 'white'], 'garden', 'flower')):
                ids = [v] if k == 's' else [C.index(x) for x in v] if k == 'c' else [(W if k == 'w' else DO).index(v)]
                for i in ids:
                    await g.evaluate(f"document.getElementById('o{i}').click()")
                if k == 'c':
                    await g.evaluate("document.getElementById('next').click()")
            await g.locator('.match [data-b]').first.click()
            await g.wait_for_timeout(800)
            await g.evaluate("[...document.querySelectorAll('dialog')].forEach(d => d.open && d.close())")

        for vw, vh in ((390, 844), (1280, 800)):
            g = await page(vw, vh)
            vis = await welcome_visible(g)
            check(f'{vw}x{vh} first visit shows the welcome tip #welcome', vis)
            if vis:
                text = await g.locator('#welcome').inner_text()
                low = text.lower()
                check(f'{vw}x{vh} welcome tip explains the 3 steps', 'i saw a bird' in low and 'outside' in low and 'seed' in low and 'shop' in low and 'book' in low, text[:240])
                check(f'{vw}x{vh} welcome tip step 1 has no "log it with quick clues"', 'log it with quick clues' not in low, text[:240])
                check(f'{vw}x{vh} welcome tip step 1 reads: Spot a real bird outside and tap "I saw a bird".', 'spot a real bird outside and tap "i saw a bird".' in ' '.join(low.split()), text[:240])
                dismiss = g.locator('#welcome button')
                names = [((await dismiss.nth(i).inner_text()) + ' ' + (await dismiss.nth(i).get_attribute('aria-label') or '')).strip() for i in range(await dismiss.count())]
                check(f'{vw}x{vh} welcome tip has a dismiss button', any(re.search(r'got it|close|dismiss|×|✕|✖', x, re.I) for x in names), str(names))
                wb = await g.locator('#welcome').bounding_box()
                hits = [s for s in BUTTONS if await g.locator(s).count() and await g.locator(s).is_visible() and overlap(wb, await g.locator(s).bounding_box())]
                check(f'{vw}x{vh} welcome tip does not cover the buttons', not hits, str(hits))
                check(f'{vw}x{vh} welcome tip clear of bottom-right 80x80 corner', not overlap(wb, {'x': vw - 80, 'y': vh - 80, 'width': 80, 'height': 80}), str(wb))
                check(f'{vw}x{vh} welcome tip is not a modal dialog', not await g.evaluate("[...document.querySelectorAll('dialog')].some(d => d.open)"))
            blocked = [s for s in ('#saw', '#bookb', '#shopb', '#btnFeedback') if await top_at(g, s) != s]
            check(f'{vw}x{vh} nothing blocks I saw a bird, Book, Shop, Feedback on first visit', not blocked, str(blocked))
            try:
                await g.click('#saw', timeout=3000)
                check(f'{vw}x{vh} I saw a bird opens on first visit', await g.evaluate("document.getElementById('log').open"))
                await g.evaluate("document.getElementById('log').close()")
            except Exception as e:
                check(f'{vw}x{vh} I saw a bird opens on first visit', False, str(e)[:120])
            moved = await g.evaluate("document.querySelector('#scene').getAttribute('viewBox')")
            await g.mouse.move(vw / 2, vh / 2)
            await g.mouse.down()
            await g.mouse.move(vw / 2 - 120, vh / 2, steps=8)
            await g.mouse.up()
            await g.wait_for_timeout(300)
            check(f'{vw}x{vh} garden can still be dragged on first visit', await g.evaluate("document.querySelector('#scene').getAttribute('viewBox')") != moved or vw >= 1280)

            how = g.locator('#btnHow')
            hvis = await how.count() > 0 and await how.is_visible()
            check(f'{vw}x{vh} How to play button #btnHow visible', hvis)
            if hvis:
                name = ((await how.inner_text()) + ' ' + (await how.get_attribute('aria-label') or '')).lower()
                check(f'{vw}x{vh} How to play button is named How to play', 'how to play' in name, name)
                hb = await how.bounding_box()
                check(f'{vw}x{vh} How to play is in the bottom third', hb['y'] >= vh * 2 / 3, f"top {hb['y']:.0f}")
                check(f'{vw}x{vh} How to play clear of bottom-right 80x80 corner', not overlap(hb, {'x': vw - 80, 'y': vh - 80, 'width': 80, 'height': 80}), str(hb))
                check(f'{vw}x{vh} How to play is clickable (not covered)', await top_at(g, '#btnHow') == '#btnHow')
                await how.click()
                await g.wait_for_timeout(300)
                sheet = await g.evaluate("() => { const d = [...document.querySelectorAll('dialog')].find(d => d.open); return d ? d.innerText : null }")
                check(f'{vw}x{vh} How to play opens a sheet', sheet is not None)
                if sheet is not None:
                    low = sheet.lower()
                    check(f'{vw}x{vh} How to play sheet explains the loop', 'i saw a bird' in low and 'seed' in low and 'shop' in low and 'book' in low, sheet[:240])
                    check(f'{vw}x{vh} How to play step 1 has no "log it with quick clues"', 'log it with quick clues' not in low, sheet[:240])
                    check(f'{vw}x{vh} How to play step 1 reads: Spot a real bird outside and tap "I saw a bird".', 'spot a real bird outside and tap "i saw a bird".' in ' '.join(low.split()), sheet[:240])
                    await g.keyboard.press('Escape')
                    await g.wait_for_timeout(300)
                    check(f'{vw}x{vh} How to play sheet closes with Escape', not await g.evaluate("[...document.querySelectorAll('dialog')].some(d => d.open)"))
                await g.click('#shopb')
                await g.click('#arr')
                await g.wait_for_timeout(300)
                check(f'{vw}x{vh} How to play hidden while arranging the garden', not await how.is_visible())
                if vis:
                    check(f'{vw}x{vh} welcome tip hidden while arranging the garden', not await g.locator('#welcome').is_visible())
                await g.click('#done')
                await g.wait_for_timeout(300)

            if vis:
                try:
                    await g.locator('#welcome button').first.click(timeout=3000)
                    await g.wait_for_timeout(300)
                    check(f'{vw}x{vh} dismiss hides the welcome tip', not await welcome_visible(g))
                    await g.reload(wait_until='domcontentloaded')
                    await g.wait_for_timeout(400)
                    check(f'{vw}x{vh} dismissed welcome tip stays hidden after reload', not await welcome_visible(g))
                except Exception as e:
                    check(f'{vw}x{vh} dismiss hides the welcome tip', False, str(e)[:120])

            g = await page(vw, vh)
            await log_tui(g)
            logged = await g.evaluate("(JSON.parse(localStorage.getItem('birdr.v1') || '{}').sightings || []).length")
            check(f'{vw}x{vh} test logged a bird', logged >= 1, str(logged))
            check(f'{vw}x{vh} welcome tip hidden after logging a bird', not await welcome_visible(g))
            await g.reload(wait_until='domcontentloaded')
            await g.wait_for_timeout(400)
            check(f'{vw}x{vh} welcome tip stays hidden after logging and reloading', not await welcome_visible(g))
            check(f'{vw}x{vh} How to play still available after logging', await g.locator('#btnHow').count() > 0 and await g.locator('#btnHow').is_visible())

        check('no page errors', not errs, str(errs))
        await b.close()
    print(f'{len(passed)} passed, {len(failed)} failed')
    raise SystemExit(1 if failed else 0)

asyncio.run(main())
