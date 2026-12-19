"""Western Springs Lakeside: 9 new NZ waterbirds. Run: /workspace/birdn-feedback/venv/bin/python3 tests/western_springs_birds.py"""
import pathlib, asyncio, json, time, subprocess
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
U = (ROOT / 'index.html').as_uri()
D = 86400000
C = ['black', 'white', 'grey', 'brown', 'green', 'blue', 'orange', 'yellow']
W = ['garden', 'bush', 'open', 'water', 'air', 'tree']
DO = ['ground', 'flit', 'flower', 'perch', 'swim', 'fly']
US_REGIONS = ('us-west', 'us-midwest', 'us-south', 'us-northeast')

# (maori, english, macron-free maori search, short english search)
NEW = [
    ('Wāna Mangu', 'Black swan', 'wana mangu', 'black swan'),
    ('Pārera', 'Grey duck', 'parera', 'grey duck'),
    ('Pāpango', 'New Zealand scaup', 'papango', 'scaup'),
    ('Kaipo Ahitereiria', 'Australasian coot', 'kaipo', 'coot'),
    ('Weweia', 'New Zealand dabchick', 'weweia', 'dabchick'),
    ('Kāruhiruhi', 'Pied shag', 'karuhiruhi', 'pied shag'),
    ('Kawaupaka', 'Little shag', 'kawaupaka', 'little shag'),
    ('Kawau tūī', 'Little black shag', 'kawau tui', 'little black shag'),
    ('Kōtuku ngutupapa', 'Royal spoonbill', 'kotuku ngutupapa', 'spoonbill'),
]
EXISTING_SIGN = ['putangi', 'mallard', 'pukeko', 'matuku', 'kotare']

# existing NZ clue accuracy table from tests/birds_and_import.py
T = {'Pīwakawaka': (0, ['brown', 'orange'], 'garden', 'flit'), 'Tūī': (1, ['black', 'white'], 'garden', 'flower'), 'Kererū': (2, ['green', 'white'], 'bush', 'perch'), 'Pūkeko': (3, ['blue', 'orange'], 'open', 'ground'), 'Ruru': (1, ['brown', 'yellow'], 'bush', 'perch'),
'Tauhou': (0, ['green', 'white'], 'garden', 'flit'), 'Riroriro': (0, ['grey', 'white'], 'bush', 'flit'), 'Korimako': (0, ['green', 'brown'], 'bush', 'flower'), 'Kōtare': (1, ['blue', 'yellow'], 'water', 'perch'), 'Warou': (0, ['blue', 'orange'], 'air', 'fly'), 'Tarāpunga': (2, ['white', 'grey'], 'water', 'ground'), 'Karoro': (3, ['white', 'black'], 'water', 'ground'), 'Mallard': (3, ['green', 'brown'], 'water', 'swim'),
'House sparrow': (0, ['brown', 'grey'], 'garden', 'ground'), 'Blackbird': (1, ['black', 'yellow'], 'garden', 'ground'), 'Song thrush': (1, ['brown', 'white'], 'garden', 'ground'), 'Starling': (1, ['black', 'green'], 'open', 'ground'), 'Myna': (1, ['brown', 'yellow'], 'open', 'ground'), 'Magpie': (2, ['black', 'white'], 'open', 'ground'), 'Goldfinch': (0, ['yellow', 'orange'], 'open', 'flit'),
'Kākāriki': (1, ['green', 'orange'], 'bush', 'flit'), 'Kākā': (2, ['brown', 'orange'], 'bush', 'fly'), 'Kea': (3, ['green', 'orange'], 'open', 'ground'), 'Weka': (3, ['brown'], 'bush', 'ground'), 'Toutouwai': (0, ['grey', 'white'], 'bush', 'ground'), 'Miromiro': (0, ['black', 'white'], 'bush', 'flit'), 'Tīeke': (1, ['black', 'orange'], 'bush', 'flit'), 'Hihi': (0, ['black', 'yellow'], 'bush', 'flower'), 'Kōkako': (2, ['grey', 'blue'], 'bush', 'perch'), 'Tītitipounamu': (0, ['green', 'white'], 'bush', 'flit'),
'Takahē': (3, ['blue', 'green'], 'open', 'ground'), 'Kiwi': (3, ['brown'], 'bush', 'ground'), 'Kārearea': (2, ['brown', 'white'], 'air', 'fly'), 'Kāhu': (3, ['brown'], 'air', 'fly'), 'Kororā': (2, ['blue', 'white'], 'water', 'swim'), 'Matuku moana': (3, ['grey', 'white'], 'water', 'ground'), 'Tōrea': (3, ['black', 'orange'], 'water', 'ground'), 'Pūtangitangi': (3, ['orange', 'white'], 'open', 'ground'), 'Whio': (3, ['blue', 'grey'], 'water', 'swim'), 'Poaka': (2, ['white', 'black'], 'water', 'ground')}

passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))

def extract_birds():
    src = (ROOT / 'index.html').read_text()
    start, end = src.find('const BIRDS=['), src.find('const CLUES=[')
    snippet = src[start:end] + '\nconsole.log(JSON.stringify(BIRDS.map(b => ({id:b.id, maori:b.maori, name:b.name||"", sci:b.sci||"", regions:b.regions||[], size:b.size, colours:b.colours, where:b.where, doing:b.doing, seeds:b.seeds, tell:b.tell||"", fact:b.fact||"", scale:b.scale, flutter:b.flutter, flap:b.flap, spots:b.spots, sign:b.sign, box:b.box||"", art:!!b.art}))));'
    return json.loads(subprocess.check_output(['node', '-e', snippet], text=True))

async def main():
    birds = extract_birds()
    nz = [b for b in birds if 'nz' in b['regions']]
    by_maori = {b['maori']: b for b in nz}
    check('NZ has 49 birds', len(nz) == 49, str(len(nz)))
    for i in EXISTING_SIGN:
        check(f'existing sign bird {i} still in NZ', any(b['id'] == i for b in nz))
    new_ids = {}
    for maori, eng, _, _ in NEW:
        b = by_maori.get(maori)
        check(f'NZ includes {maori} ({eng})', b is not None)
        if not b:
            continue
        new_ids[maori] = b['id']
        check(f'{maori}: English name is {eng}', b['name'] == eng, b['name'])
        missing = [k for k in ('id', 'seeds', 'sci', 'size', 'colours', 'where', 'doing', 'tell', 'fact', 'scale', 'flutter', 'flap', 'spots', 'sign') if b.get(k) in (None, '', [])]
        check(f'{maori}: has all data fields and art', not missing and b['art'], str(missing))
        check(f'{maori}: NZ only (not in any US region)', b['regions'] == ['nz'], str(b['regions']))
    for r in US_REGIONS:
        ids = {b['id'] for b in birds if r in b['regions']}
        clash = [m for m, i in new_ids.items() if i in ids]
        check(f'{r}: none of the new NZ birds appear', not clash and len(new_ids) == 9, str(clash or len(new_ids)))

    async with async_playwright() as p:
        br = await p.chromium.launch(channel='chrome')
        errs = []
        now = int(time.time() * 1000)

        async def page(store=None, w=390, h=844, region=None):
            g = await (await br.new_context(viewport={'width': w, 'height': h})).new_page()
            g.on('pageerror', lambda e: errs.append(str(e)))
            await g.goto(U, wait_until='domcontentloaded')
            await g.evaluate("localStorage.setItem('birdr.welcome','1')")
            if store is not None or region:
                s = dict(store or {})
                if region: s['region'] = region
                await g.evaluate("s=>localStorage.setItem('birdr.v1',s)", json.dumps(s))
            await g.reload(wait_until='domcontentloaded')
            await g.wait_for_timeout(400)
            return g

        async def clues(g, size, colours, where, doing):
            await g.click('#saw')
            await g.wait_for_timeout(60)
            await g.evaluate("document.getElementById('unsure').click()" if size is None else f"document.getElementById('o{size}').click()")
            for col in colours[:2]:
                await g.evaluate(f"document.getElementById('o{C.index(col)}').click()")
            await g.evaluate("document.getElementById('next').click()")
            await g.evaluate(f"document.getElementById('o{W.index(where)}').click()")
            await g.evaluate(f"document.getElementById('o{DO.index(doing)}').click()")
            names = await g.locator('.match .name').all_inner_texts()
            await g.evaluate("document.getElementById('log').close()")
            return [n.strip() for n in names]

        async def search(g, q):
            await g.click('#saw')
            await g.wait_for_timeout(100)
            await g.locator('#birdSearch').fill(q)
            await g.wait_for_timeout(150)
            names = [n.strip() for n in await g.locator('#login .match .name').all_inner_texts()]
            await g.evaluate("document.getElementById('log').close()")
            return names

        # Book: 49 tiles, all unlocked, valid art for the 9 new birds; dynamic counts say 49
        allnz = {'sightings': [{'id': b['id'], 'at': now - D} for b in nz]}
        g = await page(allnz)
        await g.click('#bookb')
        await g.wait_for_timeout(200)
        book = await g.evaluate("""() => {
            const tiles = [...document.querySelectorAll('#bookin .tiles .tile')];
            const ok = s => { if (!s) return false; const r = s.getBoundingClientRect();
                return r.width > 0 && r.height > 0 && s.querySelectorAll('path,circle,ellipse,polygon').length >= 3 && !/NaN|undefined/.test(s.innerHTML); };
            return { count: tiles.length, text: document.getElementById('bookin').innerText,
                tiles: tiles.map(t => ({ label: t.textContent.trim(), ok: ok(t.querySelector('svg')) })) };
        }""")
        check('NZ Book shows 49 tiles', book['count'] == 49, str(book['count']))
        check('NZ Book text says 49', '49' in book['text'] and '40' not in book['text'], book['text'][:120])
        for maori, eng, _, _ in NEW:
            t = [x for x in book['tiles'] if x['label'].startswith(maori)]
            check(f'Book: {maori} unlocked with valid SVG art', bool(t) and t[0]['ok'] and 'Not seen yet' not in t[0]['label'], str(t))
        check('Book: every NZ tile has valid SVG art', all(x['ok'] for x in book['tiles']))
        await g.click('#shutbook')
        how = await g.evaluate("document.getElementById('how').textContent")
        check('How to play says 49 NZ birds', '49 NZ' in how and '40 NZ' not in how, how[-200:])

        # Search by name, English and macron-free Maori
        g = await page()
        for maori, eng, mq, eq in NEW:
            for q in (eq, mq):
                names = await search(g, q)
                check(f'search "{q}" finds {maori}', maori in names, str(names))
        # Clues: each new bird's own clues land it in the top 3
        for maori, eng, _, _ in NEW:
            b = by_maori.get(maori)
            if not b:
                check(f'clues for {maori} land it in top 3', False, 'bird missing')
                continue
            r = await clues(g, b['size'][0], b['colours'][:2], b['where'][0], b['doing'][0])
            check(f'clues for {maori} land it in top 3', maori in r, str(r))
        # Existing NZ birds still match well
        top3, first = 0, 0
        lost = []
        for n, a in T.items():
            r = await clues(g, *a)
            top3 += n in r
            first += r[:1] == [n]
            if n not in r: lost.append((n, r))
        print(f'  existing NZ: first {first}/40, top3 {top3}/40')
        check('existing 40 NZ birds still all in top 3 for their clues', top3 == 40, str(lost))
        check('existing NZ birds: at least 38 of 40 ranked first', first >= 38, str(first))

        # Search in US West does not return the new NZ birds
        gu = await page(region='us-west')
        for q in ('black swan', 'spoonbill', 'shag', 'coot'):
            names = await search(gu, q)
            check(f'US West search "{q}" shows no NZ-only new birds', not any(m in names for m, *_ in NEW), str(names))

        # End-to-end logging of Black swan and Royal spoonbill
        for maori, q in (('Wāna Mangu', 'black swan'), ('Kōtuku ngutupapa', 'spoonbill')):
            g = await page()
            seeds_before = await g.locator('#seeds').inner_text()
            await g.click('#saw')
            await g.wait_for_timeout(100)
            await g.locator('#birdSearch').fill(q)
            await g.wait_for_timeout(150)
            btn = g.locator(f'#login .match:has(.name:text-is("{maori}")) button')
            check(f'{maori}: search result has a That\'s it button', await btn.count() == 1, str(await btn.count()))
            if await btn.count() == 1:
                await btn.first.click()
                await g.wait_for_timeout(1500)
            saved = await g.evaluate("JSON.parse(localStorage.getItem('birdr.v1') || '{}')")
            bid = new_ids.get(maori)
            check(f'{maori}: logging saves the sighting', bid is not None and any(s['id'] == bid for s in saved.get('sightings', [])), str(saved.get('sightings')))
            check(f'{maori}: logging awards seeds', (await g.locator('#seeds').inner_text()) != seeds_before)
            labels = await g.evaluate("[...document.querySelectorAll('.bird')].map(x=>x.getAttribute('aria-label').split(',')[0])")
            check(f'{maori}: visits the garden after logging', maori in labels, str(labels))
            bad = await g.evaluate("[...document.querySelectorAll('.bird')].some(x=>/NaN/.test(x.outerHTML))")
            check(f'{maori}: garden art has no NaN transforms', not bad)

        check('no page errors', not errs, str(errs[:5]))
        await br.close()

    print(f'\n{len(passed)} passed, {len(failed)} failed')

asyncio.run(main())
