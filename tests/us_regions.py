import pathlib, asyncio, json, time, subprocess
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
U = (ROOT / 'index.html').as_uri()
C = ['black', 'white', 'grey', 'brown', 'green', 'blue', 'orange', 'yellow']
W = ['garden', 'bush', 'open', 'water', 'air']
DO = ['ground', 'flit', 'flower', 'perch', 'swim', 'fly']
BUTTONS = ('#saw', '#bookb', '#shopb', '#btnFeedback', '#btnHow')
US_REGIONS = ('us-west', 'us-midwest', 'us-south', 'us-northeast')
NZ_ONLY = {'Tūī', 'Pīwakawaka', 'Kererū', 'Kiwi', 'Kea', 'Pūkeko'}
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f' ({detail})' if detail and not ok else ''))

def overlap(a, b):
    return a and b and a['x'] < b['x'] + b['width'] and b['x'] < a['x'] + a['width'] and a['y'] < b['y'] + b['height'] and b['y'] < a['y'] + a['height']

def extract_birds():
    src = (ROOT / 'index.html').read_text()
    start = src.find('const BIRDS=[')
    end = src.find('const CLUES=[')
    if start < 0 or end < 0:
        return []
    snippet = src[start:end] + '\nconsole.log(JSON.stringify(BIRDS.map(b => ({id:b.id, maori:b.maori, name:b.name||"", sci:b.sci||"", regions:b.regions||["nz"], size:b.size, colours:b.colours, where:b.where, doing:b.doing, seeds:b.seeds, tell:b.tell||"", fact:b.fact||""}))));'
    out = subprocess.check_output(['node', '-e', snippet], text=True)
    return json.loads(out)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        errs = []

        async def page(w=390, h=844):
            g = await (await b.new_context(viewport={'width': w, 'height': h})).new_page()
            g.on('pageerror', lambda e: errs.append(str(e)))
            await g.goto(U, wait_until='domcontentloaded')
            await g.wait_for_timeout(400)
            return g

        async def run_clues(g, size, colours, where, doing):
            await g.click('#saw')
            await g.wait_for_timeout(60)
            # size
            if size is None:
                await g.evaluate("document.getElementById('unsure').click()")
            else:
                await g.evaluate(f"document.getElementById('o{size}').click()")
            # colours (up to 2)
            for col in colours[:2]:
                await g.evaluate(f"document.getElementById('o{C.index(col)}').click()")
            await g.evaluate("document.getElementById('next').click()")
            # where
            await g.evaluate(f"document.getElementById('o{W.index(where)}').click()")
            # doing
            await g.evaluate(f"document.getElementById('o{DO.index(doing)}').click()")
            names = await g.locator('.match .name').all_inner_texts()
            await g.evaluate("document.getElementById('log').close()")
            return names

        async def get_book_tiles(g):
            await g.click('#bookb')
            await g.wait_for_timeout(150)
            info = await g.evaluate("""() => {
                const body = document.getElementById('bookin');
                const tiles = [...body.querySelectorAll('.tiles .tile')];
                const svgsOk = tiles.every(t => {
                    const s = t.querySelector('svg');
                    if (!s) return false;
                    const r = s.getBoundingClientRect();
                    return r.width > 0 && r.height > 0 && s.querySelectorAll('path,circle,ellipse,polygon').length >= 3;
                });
                return { count: tiles.length, svgsOk, text: body.innerText };
            }""")
            await g.click('#shutbook')
            await g.wait_for_timeout(100)
            return info

        async def get_all_bird_names_in_log(g):
            await g.click('#saw')
            await g.wait_for_timeout(60)
            for _ in range(4):
                await g.evaluate("document.getElementById('unsure').click()")
            await g.evaluate("document.getElementById('none').click()")
            names = await g.evaluate("""() => [...document.querySelectorAll('#login .tiles .tile')].map(t => {
                const clone = t.cloneNode(true);
                clone.querySelectorAll('svg,small').forEach(e => e.remove());
                return clone.textContent.trim();
            })""")
            await g.evaluate("document.getElementById('log').close()")
            return names

        # 1. Country & US Region dropdowns at the beginning
        g = await page(390, 844)
        country = g.locator('#countrySelect')
        us_region = g.locator('#usRegionSelect')
        check('country dropdown #countrySelect visible on first visit', await country.count() == 1 and await country.is_visible())
        if await country.count() == 1:
            opts = await country.evaluate("el => [...el.options].map(o => ({v:o.value, t:o.textContent.trim()}))")
            vals = [o['v'] for o in opts]
            check('country dropdown has New Zealand (nz) and United States (us)', 'nz' in vals and 'us' in vals, str(opts))
            check('country defaults to nz', await country.input_value() == 'nz', await country.input_value())
            check('US region dropdown hidden when NZ selected', not await us_region.is_visible())

            # Select United States -> reveals US region dropdown
            await country.select_option('us')
            await g.wait_for_timeout(200)
            check('US region dropdown #usRegionSelect visible when United States selected', await us_region.count() == 1 and await us_region.is_visible())
            if await us_region.count() == 1:
                ropts = await us_region.evaluate("el => [...el.options].map(o => ({v:o.value, t:o.textContent.trim()}))")
                rvals = [o['v'] for o in ropts]
                check('US region dropdown has West, Midwest, South, Northeast', all(r in rvals for r in US_REGIONS), str(ropts))

            # Welcome card text reflects US region (not "40 NZ birds")
            wtxt = (await g.locator('#welcome').inner_text()).lower()
            check('welcome card does not say "40 nz birds" when US selected', '40 nz birds' not in wtxt, wtxt[:220])

            # Layout check on phone & desktop while US + region dropdown both visible
            for vw, vh in ((390, 844), (1280, 800)):
                gp = await page(vw, vh)
                await gp.locator('#countrySelect').select_option('us')
                await gp.wait_for_timeout(200)
                wb = await gp.locator('#welcome').bounding_box()
                badge = {'x': vw - 80, 'y': vh - 80, 'width': 80, 'height': 80}
                boxes = {}
                for sel in BUTTONS:
                    if await gp.locator(sel).count() and await gp.locator(sel).is_visible():
                        boxes[sel] = await gp.locator(sel).bounding_box()
                hits = [s for s, bx in boxes.items() if overlap(wb, bx)]
                check(f'{vw}x{vh} welcome with US dropdowns does not cover buttons', not hits, str(hits))
                check(f'{vw}x{vh} welcome with US dropdowns clear of bottom-right 80x80 corner', not overlap(wb, badge), str(wb))
                btn_badge = [s for s, bx in boxes.items() if overlap(bx, badge)]
                check(f'{vw}x{vh} no buttons in bottom-right 80x80 corner with US active', not btn_badge, str(btn_badge))

            # Switching back to New Zealand hides US region dropdown and shows 40 NZ birds
            await country.select_option('nz')
            await g.wait_for_timeout(150)
            check('selecting New Zealand hides US region dropdown', not await us_region.is_visible())
            nz_book = await get_book_tiles(g)
            check('New Zealand Book has 40 birds', nz_book['count'] == 40, str(nz_book['count']))
            check('New Zealand Book has valid SVGs for all 40 birds', nz_book['svgsOk'])
            nz_names = set(await get_all_bird_names_in_log(g))
            check('New Zealand includes Tūī and Kiwi', 'Tūī' in nz_names and 'Kiwi' in nz_names, str(len(nz_names)))

            # 2. Check all 4 US regions: distinct bird sets, no NZ-only birds, valid SVGs, dynamic Book text
            await country.select_option('us')
            await g.wait_for_timeout(150)
            region_sets = {}
            for reg in US_REGIONS:
                await us_region.select_option(reg)
                await g.wait_for_timeout(150)
                bk = await get_book_tiles(g)
                names = set(await get_all_bird_names_in_log(g))
                region_sets[reg] = names
                check(f'{reg} has 18-35 birds', 18 <= bk['count'] <= 35 and len(names) == bk['count'], f'book={bk["count"]} log={len(names)}')
                check(f'{reg} has valid non-empty SVGs for every bird', bk['svgsOk'])
                leaked = NZ_ONLY & names
                check(f'{reg} has no NZ-only birds', not leaked, str(leaked))
                check(f'{reg} Book copy does not say "40 NZ"', '40 nz' not in bk['text'].lower(), bk['text'][:160])

            # Pairwise distinct region bird lists
            for i, r1 in enumerate(US_REGIONS):
                for r2 in US_REGIONS[i+1:]:
                    check(f'{r1} and {r2} have distinct bird lists', region_sets[r1] != region_sets[r2], f'overlap={len(region_sets[r1] & region_sets[r2])}')

            # Iconic regional species checks (case-insensitive substring match)
            def has_any(reg, candidates):
                low = {n.lower() for n in region_sets[reg]}
                return [c for c in candidates if any(c in n for n in low)]

            check('us-west has iconic Western birds', len(has_any('us-west', ["anna's hummingbird", 'scrub-jay', "steller's jay", 'acorn woodpecker', 'california quail', 'western meadowlark'])) >= 2, str(sorted(region_sets['us-west'])[:10]))
            check('us-midwest has iconic Midwestern birds', len(has_any('us-midwest', ['cardinal', 'blue jay', 'chickadee', 'sandhill crane', 'red-headed woodpecker', 'rose-breasted grosbeak'])) >= 2, str(sorted(region_sets['us-midwest'])[:10]))
            check('us-south has iconic Southern birds', len(has_any('us-south', ['painted bunting', 'mockingbird', 'carolina wren', 'brown pelican', 'great egret', 'tufted titmouse', 'pileated woodpecker'])) >= 2, str(sorted(region_sets['us-south'])[:10]))
            check('us-northeast has iconic Northeastern birds', len(has_any('us-northeast', ['baltimore oriole', 'scarlet tanager', 'chickadee', 'white-breasted nuthatch', 'eastern towhee', 'ruby-throated hummingbird'])) >= 2, str(sorted(region_sets['us-northeast'])[:10]))

            # 3. Persistence across reload
            await us_region.select_option('us-west')
            await g.wait_for_timeout(150)
            await g.reload(wait_until='domcontentloaded')
            await g.wait_for_timeout(400)
            check('country persists as us after reload', await g.locator('#countrySelect').input_value() == 'us')
            check('US region persists as us-west after reload', await g.locator('#usRegionSelect').is_visible() and await g.locator('#usRegionSelect').input_value() == 'us-west')

            # 4. Log a US bird end-to-end
            seeds_before = await g.locator('#seeds').inner_text()
            await g.click('#saw')
            for _ in range(4):
                await g.evaluate("document.getElementById('unsure').click()")
            await g.evaluate("document.getElementById('none').click()")
            first_tile = g.locator('#login .tiles .tile').first
            bird_id = await first_tile.get_attribute('data-b')
            await first_tile.click()
            await g.wait_for_timeout(800)
            saved = await g.evaluate("JSON.parse(localStorage.getItem('birdr.v1') || '{}')")
            check('logging a US bird saves sighting in localStorage', any(s['id'] == bird_id for s in saved.get('sightings', [])), str(saved.get('sightings')))
            check('logging a US bird keeps region in localStorage', saved.get('region') == 'us-west', str(saved.get('region')))
            seeds_after = await g.locator('#seeds').inner_text()
            check('logging a US bird earns seeds', seeds_after != seeds_before, f'{seeds_before} -> {seeds_after}')
            in_garden = await g.locator('#birds > g').count()
            check('logged US bird appears in the garden', in_garden >= 1, str(in_garden))

            # 5. Region switcher still available in Book after welcome is hidden
            await g.click('#bookb')
            await g.wait_for_timeout(150)
            book_country = g.locator('#book #bookCountrySelect')
            book_us = g.locator('#book #bookUsRegionSelect')
            check('Book has country selector #bookCountrySelect', await book_country.count() == 1 and await book_country.is_visible())
            if await book_country.count() == 1:
                await book_us.select_option('us-south')
                await g.wait_for_timeout(150)
                saved2 = await g.evaluate("JSON.parse(localStorage.getItem('birdr.v1') || '{}')")
                check('switching region in Book updates saved region to us-south', saved2.get('region') == 'us-south', str(saved2.get('region')))
            await g.click('#shutbook')

            # 6. Backward compatibility: legacy NZ save with no region defaults to nz
            g_legacy = await page(390, 844)
            await g_legacy.evaluate("s => localStorage.setItem('birdr.v1', s)", json.dumps({'sightings': [{'id': 'tui', 'at': int(time.time()*1000)}], 'items': []}))
            await g_legacy.reload(wait_until='domcontentloaded')
            await g_legacy.wait_for_timeout(400)
            bk_legacy = await get_book_tiles(g_legacy)
            check('legacy save without region defaults to NZ (40 birds)', bk_legacy['count'] == 40, str(bk_legacy['count']))

            # 7. Every bird in every US region is found in top 3 by its canonical clues in that region
            all_birds = extract_birds()
            g_clue = await page(390, 844)
            await g_clue.locator('#countrySelect').select_option('us')
            for reg in US_REGIONS:
                await g_clue.locator('#usRegionSelect').select_option(reg)
                await g_clue.wait_for_timeout(100)
                reg_birds = [x for x in all_birds if reg in x['regions']]
                missed = []
                for x in reg_birds:
                    res = await run_clues(g_clue, x['size'][0], x['colours'][:2], x['where'][0], x['doing'][0])
                    if x['maori'] not in res:
                        missed.append(f"{x['maori']} -> {res}")
                check(f'{reg} all {len(reg_birds)} birds found in top 3 by canonical clues', len(reg_birds) >= 18 and not missed, '; '.join(missed[:5]))


        # ---------- Follow-up: regional garden scenery ----------
        SCENERY_JS = """() => ['skies','far','hillA','hillB','bush','stream','fence','beach','strung','tree','tufts'].map(id => {
            const e = document.getElementById(id); if (!e) return '';
            const html = e.innerHTML.replace(/ style="opacity: [01];"/g, ''); return e.tagName.toLowerCase() + (e.getAttribute('d') || '') + (e.getAttribute('fill') || '') + html; }).join('|')"""
        async def pick_region(g, reg):
            if reg == 'nz':
                await g.locator('#countrySelect').select_option('nz')
            else:
                await g.locator('#countrySelect').select_option('us')
                await g.wait_for_timeout(100)
                await g.locator('#usRegionSelect').select_option(reg)
            await g.wait_for_timeout(200)

        REGS = ('nz',) + US_REGIONS
        gs = await page(1280, 800)
        scenery = {}
        for reg in REGS:
            await pick_region(gs, reg)
            scenery[reg] = await gs.evaluate(SCENERY_JS)
        check('scenery: NZ garden is not empty', len(scenery['nz']) > 500, str(len(scenery['nz'])))
        for reg in US_REGIONS:
            check(f'scenery: {reg} garden differs from NZ', scenery[reg] != scenery['nz'])
        for i, r1 in enumerate(US_REGIONS):
            for r2 in US_REGIONS[i + 1:]:
                check(f'scenery: {r1} and {r2} gardens differ', scenery[r1] != scenery[r2])
        await pick_region(gs, 'nz')
        await gs.click('#bookb')
        await gs.wait_for_timeout(150)
        await gs.locator('#bookCountrySelect').select_option('us')
        await gs.wait_for_timeout(150)
        await gs.locator('#bookUsRegionSelect').select_option('us-south')
        await gs.wait_for_timeout(200)
        check('scenery: switching to South in the Book updates the garden live', await gs.evaluate(SCENERY_JS) == scenery['us-south'] and scenery['us-south'] != scenery['nz'])
        await gs.locator('#bookCountrySelect').select_option('nz')
        await gs.wait_for_timeout(200)
        check('scenery: switching back to NZ in the Book restores the NZ garden', await gs.evaluate(SCENERY_JS) == scenery['nz'])
        await gs.click('#shutbook')
        await pick_region(gs, 'us-midwest')
        await gs.reload(wait_until='domcontentloaded')
        await gs.wait_for_timeout(400)
        check('scenery: Midwest garden shown after reload', await gs.evaluate(SCENERY_JS) == scenery['us-midwest'] and scenery['us-midwest'] != scenery['nz'])
        t0 = await gs.locator('#time').inner_text()
        await gs.click('#time')
        await gs.wait_for_timeout(200)
        check('scenery: time-of-day preview still works in a US region', await gs.locator('#time').inner_text() != t0)
        await gs.click('#saw')
        for _ in range(4):
            await gs.evaluate("document.getElementById('unsure').click()")
        await gs.evaluate("document.getElementById('none').click()")
        await gs.locator('#login .tiles .tile').first.click()
        await gs.wait_for_timeout(1500)
        check('scenery: logged bird still visits the US garden', await gs.locator('#birds > g').count() >= 1)

        # ---------- Follow-up: "In a tree" clue option ----------
        async def find_tree_option(g, max_steps=4):
            await g.click('#saw')
            await g.wait_for_timeout(80)
            for _ in range(max_steps):
                opts = g.locator('#login .opts button')
                for i in range(await opts.count()):
                    o = opts.nth(i)
                    if 'in a tree' in (await o.inner_text()).lower() and await o.is_visible():
                        return i
                if await g.locator('#next').count() and await g.locator('#next').is_visible():
                    await opts.first.click()
                    await g.evaluate("document.getElementById('next').click()")
                elif await g.locator('#unsure').count():
                    await g.evaluate("document.getElementById('unsure').click()")
                else:
                    break
                await g.wait_for_timeout(60)
            return None

        for reg, tree_birds in (('nz', {'Tūī', 'Kererū', 'Pīwakawaka', 'Tauhou', 'Ruru', 'Korimako', 'Kākā', 'Kōkako'}),
                                ('us-northeast', None), ('us-west', None)):
            gt = await page(390, 844)
            if reg != 'nz':
                await pick_region(gt, reg)
            idx = await find_tree_option(gt)
            check(f'{reg}: an "In a tree" option is visible in the I saw a bird flow', idx is not None, 'not found')
            if idx is None:
                continue
            btn = gt.locator('#login .opts button').nth(idx)
            box = await btn.bounding_box()
            check(f'{reg}: "In a tree" option is at least 44px tall', box and box['height'] >= 44, str(box))
            await btn.click()
            await gt.wait_for_timeout(80)
            for _ in range(3):
                if await gt.locator('.match').count():
                    break
                if await gt.locator('#next').count() and await gt.locator('#next').is_visible():
                    await gt.locator('#login .opts button').first.click()
                    await gt.evaluate("document.getElementById('next').click()")
                elif await gt.locator('#unsure').count():
                    await gt.evaluate("document.getElementById('unsure').click()")
                await gt.wait_for_timeout(60)
            names = await gt.locator('.match .name').all_inner_texts()
            check(f'{reg}: "In a tree" returns matches', len(names) >= 1, str(names))
            if tree_birds is not None:
                check(f'{reg}: "In a tree" matches include a tree bird', bool(tree_birds & set(names)), str(names))
            else:
                here = {x['maori'] for x in extract_birds() if reg in x['regions']}
                check(f'{reg}: "In a tree" matches are birds from this region', set(names) <= here and len(names) >= 1, str(names))
                ground = {'Mallard', 'Brown Pelican', 'Great Egret', 'Great Blue Heron', 'Herring Gull', 'Sandhill Crane'}
                check(f'{reg}: "In a tree" does not suggest water-only birds', not (ground & set(names)), str(names))
            await gt.evaluate("document.getElementById('log').close()")

        check('no page errors', not errs, str(errs))
        await b.close()

    print(f'{len(passed)} passed, {len(failed)} failed')
    raise SystemExit(1 if failed else 0)

asyncio.run(main())
