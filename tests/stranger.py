import pathlib, asyncio, json, re, time, sys
from playwright.async_api import async_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent
U = (ROOT / 'index.html').as_uri()
SRC = (ROOT / 'index.html').read_text()
NZ_BIRDS = re.findall(r"id:'(\w+)'", SRC[:SRC.index("b.regions=['nz']")])  # NZ birds are defined before regions are assigned
D = 86400000
now = int(time.time() * 1000)
LOGGED = ['fantail', 'tui', 'kereru']
NOCTURNAL = ['ruru', 'kiwi', 'korora']
fails = []
def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f'  -> {detail}'))
    if not ok: fails.append(name)

# The stranger's marker in the garden: its bird id and opacity, and whether it shows a "?".
FIND = r"""()=>[...document.querySelectorAll('#birds > .stranger')].map(e=>({id:e.dataset.id,
  op:+getComputedStyle(e).opacity,q:[...e.querySelectorAll('text')].some(t=>t.textContent.trim()==='?')}))"""

# Browser clock starts at 12:00 local today but keeps ticking (real timers run).
CLOCK = '''(()=>{const R=Date,n=new R(),t=new R(n);t.setHours(12,0,0,0);const off=t-n;
class D extends R{constructor(...a){a.length?super(...a):super(R.now()+off)}static now(){return R.now()+off}}
Date=D})()'''

async def main():
  async with async_playwright() as p:
    browser = await p.chromium.launch(channel='chrome'); errs = []
    async def page(ids, tod='daytime'):
        c = await browser.new_context(viewport={'width': 390, 'height': 780})
        await c.add_init_script(CLOCK)
        g = await c.new_page(); g.on('pageerror', lambda e: errs.append(str(e)))
        await g.goto(U, wait_until='domcontentloaded')
        st = {'sightings': [{'id': i, 'at': now - D * 2} for i in ids]}
        await g.evaluate("s=>{localStorage.setItem('birdr.v1',s);localStorage.setItem('birdr.welcome','1')}", json.dumps(st))
        await g.reload(wait_until='domcontentloaded')
        await preview(g, tod)
        return g
    async def preview(g, tod):
        for _ in range(5):
            if ('Preview: ' + tod) in await g.inner_text('#time'): return
            await g.click('#time')
    async def wait_stranger(g, secs=30):
        for _ in range(secs * 2):
            f = await g.evaluate(FIND)
            if f: return f
            await g.wait_for_timeout(500)
        return []
    async def seeds(g): return int((await g.inner_text('#seeds')).split()[0])

    async def few():
        g = await page(LOGGED[:2])
        f = await wait_stranger(g)
        check('no stranger with fewer than 3 logged birds', not f, f)
        await g.context.close()

    async def day():
        g = await page(LOGGED)
        f = await wait_stranger(g)
        check('stranger appears within 30 s (day)', bool(f), f)
        if not f: return
        t0 = time.time()
        r = await g.evaluate("()=>{const r=document.querySelector('#birds > .stranger').getBoundingClientRect();return[r.top,r.bottom,document.querySelector('#top').getBoundingClientRect().bottom,document.querySelector('#foot').getBoundingClientRect().top]}")
        check('stranger is visible above #foot', r[0] >= r[2] and r[1] <= r[3], r)
        check('stranger is semi-transparent with ?', f[0]['op'] < 1 and f[0]['q'], f)
        check('day stranger is a non-nocturnal regional bird', f[0]['id'] in NZ_BIRDS and f[0]['id'] not in NOCTURNAL, f)
        check('day stranger was not logged before', f[0]['id'] not in LOGGED, f)
        await g.locator('#birds > .stranger').dispatch_event('click')
        card = await g.inner_text('#card')
        check('tap shows stranger card', 'A stranger!' in card and 'Seen one outside? Log it and it will stay' in card, card)
        check('card has "I saw this bird"', 'I saw this bird' in card, card)
        # The stranger stays 60-90 s, so it must still be here well after appearing.
        await g.locator('#shut').click()
        await g.wait_for_timeout(max(0, 45 - (time.time() - t0)) * 1000)
        check('stranger still present 45 s after appearing', bool(await g.evaluate(FIND)))
        await g.locator('#birds > .stranger').dispatch_event('click')
        seeds0 = await seeds(g)
        await g.get_by_role('button', name='I saw this bird').click()
        await g.wait_for_timeout(600)
        st = await g.evaluate("JSON.parse(localStorage.getItem('birdr.v1'))")
        new = [s for s in st['sightings'] if s['id'] not in LOGGED]
        check('"I saw this bird" logs the stranger', len(new) == 1 and new[0]['id'] == f[0]['id'], st['sightings'])
        check('logged stranger earns first-sighting seeds', bool(new) and new[0]['v'] > 0 and await seeds(g) == seeds0 + new[0]['v'], (seeds0, new))
        check('stranger removed after logging', not await g.evaluate(FIND))
        await g.context.close()

    async def leaves():
        g = await page(LOGGED)
        if not await wait_stranger(g):
            check('stranger leaves within 90 s', False, 'no stranger'); return
        t0 = time.time()
        while time.time() - t0 < 95 and await g.evaluate(FIND): await g.wait_for_timeout(1000)
        check('stranger leaves within 90 s', not await g.evaluate(FIND), f'{time.time()-t0:.0f}s')
        await g.reload(wait_until='domcontentloaded')
        await preview(g, 'daytime')
        f = await wait_stranger(g)
        check('no second stranger the same day after reload', not f, f)
        await g.context.close()

    async def night():
        g = await page(LOGGED, tod='night')
        f = await wait_stranger(g)
        check('stranger appears within 30 s (night)', bool(f), f)
        if f:
            check('night stranger is nocturnal', f[0]['id'] in NOCTURNAL, f)
        await g.context.close()

    async def region():
        # mallard, sparrow and starling exist in NZ and every US region, so log them
        # to guarantee the stranger is NZ-only and must go on switching to the US.
        g = await page(LOGGED + ['mallard', 'sparrow', 'starling'])
        if not await wait_stranger(g):
            check('stranger removed on region switch', False, 'no stranger'); return
        await g.evaluate("e=>{e.value='us';e.dispatchEvent(new Event('change'))}", await g.query_selector('#countrySelect'))
        await g.wait_for_timeout(1500)
        check('stranger removed on region switch', not await g.evaluate(FIND))
        await g.context.close()

    async def normal_log():
        g = await page(LOGGED)
        if not await wait_stranger(g):
            check('stranger removed when logged normally', False, 'no stranger'); return
        await g.locator('#birds > .stranger').dispatch_event('click')
        name = re.search(r'looks like an? (.+?)\. Seen', await g.inner_text('#card')).group(1)
        await g.locator('#shut').click()
        await g.click('#saw')
        await g.fill('#birdSearch', name)
        await g.locator('#log [data-b]').first.click()
        await g.wait_for_timeout(1500)
        check('stranger removed when logged normally', not await g.evaluate(FIND))
        await g.context.close()

    await asyncio.gather(few(), day(), leaves(), night(), region(), normal_log())
    check('no page errors', not errs, errs)
    await browser.close()
  print('FAILURES:', len(fails)); sys.exit(1 if fails else 0)
asyncio.run(main())
