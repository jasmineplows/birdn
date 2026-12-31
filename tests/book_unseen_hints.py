"""Acceptance: tapping an unseen Bird Book silhouette opens a "where to look" hint with no species name.
Run: /workspace/birdn-feedback/venv/bin/python3 tests/book_unseen_hints.py"""
import pathlib, asyncio, sys, json, time, re
from playwright.async_api import async_playwright

U = (pathlib.Path(__file__).resolve().parent.parent / 'index.html').as_uri()
D = 86400000
passed, failed = [], []
NZ6 = ['fantail', 'tui', 'kereru', 'pukeko', 'ruru', 'tauhou']

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        errs = []

        async def page(ids, region='nz'):
            g = await (await b.new_context(viewport={'width': 390, 'height': 780})).new_page()
            g.on('pageerror', lambda e: errs.append(str(e)))
            await g.goto(U, wait_until='domcontentloaded')
            now = int(time.time() * 1000)
            store = {'region': region, 'sightings': [{'id': i, 'at': now - D} for i in ids]}
            await g.evaluate("s => { localStorage.setItem('birdr.v1', s); localStorage.setItem('birdr.welcome', '1') }", json.dumps(store))
            await g.reload(wait_until='domcontentloaded')
            await g.wait_for_timeout(400)
            await g.click('#bookb')
            await g.wait_for_timeout(300)
            return g

        async def open_dialogs_text(g):
            return await g.evaluate("""() => [...document.querySelectorAll('dialog[open]')].map(d => ({id: d.id, text: d.innerText}))
                .concat([...document.querySelectorAll('#toast.on, [role=dialog]')].filter(e => e.offsetParent !== null || e.id === 'toast').map(e => ({id: 'x' + (e.id || e.className), text: e.innerText})))""")

        async def tiles(g):
            return g.locator('#bookin .tiles > *')

        # ---------- NZ ----------
        g = await page(NZ6)
        tl = await tiles(g)
        n = await tl.count()
        check('NZ: Book shows 49 tiles', n == 49, str(n))
        unseen = [i for i in range(n) if 'Not seen yet' in await tl.nth(i).inner_text()]
        check('NZ: 43 unseen tiles', len(unseen) == 43, str(len(unseen)))
        tags = [await tl.nth(i).evaluate('e => e.tagName') for i in unseen]
        check('NZ: unseen tiles are buttons', all(t == 'BUTTON' for t in tags), str(set(tags)))

        before = await open_dialogs_text(g)
        await tl.nth(unseen[0]).click()
        await g.wait_for_timeout(300)
        after = await open_dialogs_text(g)
        new = [d for d in after if d['id'] not in [x['id'] for x in before]]
        hint = hint_text(before, after)
        check('NZ: tapping an unseen silhouette opens a hint', bool(new) and len(hint.strip()) > 0, str(after))
        low = hint.lower()
        check('NZ: hint has a size phrase', 'sized' in low or 'size' in low, hint)
        habitats = ['garden', 'bush', 'forest', 'water', 'coast', 'beach', 'grass', 'open', 'tree', 'air', 'sky']
        check('NZ: hint has at least one habitat phrase', any(h in low for h in habitats), hint)
        check('NZ: hint shows the seed value', 'seed' in low and re.search(r'\d+', hint) is not None, hint)
        leaked = leaked_names(hint, NZ_NAMES)
        check('NZ: hint text contains no species name', not leaked, f'leaked={leaked} hint={hint}')

        # close hint if open
        for d in new:
            await g.evaluate("id => { const d = document.getElementById(id); if (d && d.open) d.close() }", d['id'])
        await g.wait_for_timeout(200)
        if not await g.evaluate("document.getElementById('book').open"):
            await g.click('#bookb'); await g.wait_for_timeout(300)

        # Kiwi is unseen (index 31 in NZ book order)
        tl = await tiles(g)
        kiwi = tl.nth(31)
        check('NZ: Kiwi tile is unseen', 'Not seen yet' in await kiwi.inner_text(), await kiwi.inner_text())
        before = await open_dialogs_text(g)
        await kiwi.click()
        await g.wait_for_timeout(300)
        after = await open_dialogs_text(g)
        khint = hint_text(before, after).lower()
        check('NZ: Kiwi hint mentions night', 'night' in khint or 'dark' in khint, khint)
        check('NZ: Kiwi hint does not name Kiwi', 'kiwi' not in khint, khint)
        for d in after:
            if d['id'] != 'book':
                await g.evaluate("id => { const d = document.getElementById(id); if (d && d.open) d.close() }", d['id'])
        await g.wait_for_timeout(200)
        if not await g.evaluate("document.getElementById('book').open"):
            await g.click('#bookb'); await g.wait_for_timeout(300)

        # logged tile still opens normal bird card
        tl = await tiles(g)
        await tl.nth(1).click()
        await g.wait_for_timeout(300)
        card_open = await g.evaluate("document.getElementById('card').open")
        card_text = await g.locator('#card').inner_text() if card_open else ''
        check('NZ: logged tile still opens the normal bird card', card_open and 'Tūī' in card_text, card_text[:200])
        await g.close()

        # ---------- US West ----------
        g = await page(['amrobin', 'mallard'], 'us-west')
        tl = await tiles(g)
        n = await tl.count()
        unseen = [i for i in range(n) if 'Not seen yet' in await tl.nth(i).inner_text()]
        check('US West: has unseen tiles', len(unseen) > 0, str(n))
        tags = [await tl.nth(i).evaluate('e => e.tagName') for i in unseen]
        check('US West: unseen tiles are buttons', bool(tags) and all(t == 'BUTTON' for t in tags), str(set(tags)))
        before = await open_dialogs_text(g)
        if unseen:
            await tl.nth(unseen[0]).click()
            await g.wait_for_timeout(300)
        after = await open_dialogs_text(g)
        hint = hint_text(before, after)
        low = hint.lower()
        check('US West: tapping an unseen silhouette opens a hint', len(hint.strip()) > 0, str(after))
        check('US West: hint has a size phrase', 'sized' in low or 'size' in low, hint)
        check('US West: hint has at least one habitat phrase', any(h in low for h in habitats), hint)
        check('US West: hint shows the seed value', 'seed' in low, hint)
        leaked = leaked_names(hint, US_NAMES)
        check('US West: hint text contains no species name', not leaked, f'leaked={leaked} hint={hint}')
        await g.close()

        check('no page errors', not errs, str(errs))
        await b.close()
    print(f'{len(passed)} passed, {len(failed)} failed')
    sys.exit(1 if failed else 0)

def hint_text(before, after):
    """Text that appeared after the tap: new dialogs/overlays, plus lines newly added inside the Book."""
    ids = {x['id'] for x in before}
    parts = [d['text'] for d in after if d['id'] not in ids]
    b0 = next((d['text'] for d in before if d['id'] == 'book'), '')
    b1 = next((d['text'] for d in after if d['id'] == 'book'), '')
    old = set(b0.splitlines())
    parts += [ln for ln in b1.splitlines() if ln not in old]
    return chr(10).join(parts)

def leaked_names(text, names):
    low = text.lower()
    out = []
    for nm in names:
        for m in re.finditer(re.escape(nm.lower()), low):
            if low[m.end():m.end() + 6] == '-sized':
                continue
            out.append(nm)
    return out

NZ_NAMES = ["Pīwakawaka","Fantail","Tūī","Kererū","New Zealand pigeon","Pūkeko","Ruru","Morepork","Tauhou","Silvereye","Riroriro","Grey warbler","Korimako","Bellbird","Kōtare","Sacred kingfisher","Warou","Welcome swallow","Tarāpunga","Red-billed gull","Karoro","Black-backed gull","Mallard","House sparrow","Blackbird","Song thrush","Starling","Myna","Magpie","Goldfinch","Kākāriki","Parakeet","Kākā","Kea","Weka","Toutouwai","Robin","Miromiro","Tomtit","Tīeke","Saddleback","Hihi","Stitchbird","Kōkako","Tītitipounamu","Rifleman","Takahē","Kiwi","Kārearea","New Zealand falcon","Kāhu","Harrier hawk","Kororā","Little penguin","Matuku moana","White-faced heron","Tōrea","Oystercatcher","Pūtangitangi","Paradise shelduck","Whio","Blue duck","Poaka","Pied stilt","Wāna Mangu","Black swan","Pārera","Grey duck","Pāpango","New Zealand scaup","Kaipo Ahitereiria","Australasian coot","Weweia","New Zealand dabchick","Kāruhiruhi","Pied shag","Kawaupaka","Little shag","Kawau tūī","Little black shag","Kōtuku ngutupapa","Royal spoonbill"]
US_NAMES = ["Mallard","House sparrow","Starling","American Robin","Mourning Dove","House Finch","American Goldfinch","Red-tailed Hawk","Great Blue Heron","Bald Eagle","Song Sparrow","Downy Woodpecker","Cedar Waxwing","Barn Swallow","Northern Flicker","Dark-eyed Junco","Anna's Hummingbird","California Scrub-Jay","Steller's Jay","Acorn Woodpecker","California Quail","Western Meadowlark","Bushtit","Western Bluebird","Black Phoebe","Northern Cardinal","Blue Jay","Black-capped Chickadee","Eastern Bluebird","Rose-breasted Grosbeak","Red-headed Woodpecker","Sandhill Crane","White-breasted Nuthatch","Red-winged Blackbird","Painted Bunting","Northern Mockingbird","Carolina Wren","Tufted Titmouse","Ruby-throated Hummingbird","Brown Pelican","Great Egret","Pileated Woodpecker","Red-bellied Woodpecker","Baltimore Oriole","Scarlet Tanager","Eastern Towhee","Herring Gull"]

asyncio.run(main())
