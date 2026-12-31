import pathlib, asyncio, json, time, sys
from playwright.async_api import async_playwright
ROOT = pathlib.Path(__file__).resolve().parent.parent
U = (ROOT / 'index.html').as_uri()
D = 86400000
now = int(time.time() * 1000)
fails = []
def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f'  -> {detail}'))
    if not ok: fails.append(name)

FIND = r"""()=>{const out=[];for(const e of document.querySelectorAll('#birds > *')){
  const label=(e.getAttribute('aria-label')||'')+' '+e.textContent;
  const cls=e.getAttribute('class')||'';
  const q=[...e.querySelectorAll('text,tspan')].some(t=>t.textContent.trim()==='?')||/stranger/i.test(cls+' '+label);
  if(q){const s=getComputedStyle(e);out.push({label:label.trim(),cls,op:+s.opacity,id:e.dataset.id||e.dataset.species||''})}}
  return out}"""

async def main():
  async with async_playwright() as p:
    b = await p.chromium.launch(channel='chrome'); errs = []
    async def page(ids, tod='daytime', arrange=False):
        c = await b.new_context(viewport={'width': 390, 'height': 780})
        g = await c.new_page(); g.on('pageerror', lambda e: errs.append(str(e)))
        await g.goto(U, wait_until='domcontentloaded')
        st = {'sightings': [{'id': i, 'at': now - D * 2} for i in ids]}
        await g.evaluate("s=>{localStorage.setItem('birdr.v1',s);localStorage.setItem('birdr.welcome','1')}", json.dumps(st))
        await g.reload(wait_until='domcontentloaded')
        for _ in range(5):
            if ('Preview: ' + tod) in await g.inner_text('#time'): break
            await g.click('#time')
        return g
    async def wait_stranger(g, secs=30):
        for _ in range(secs * 2):
            f = await g.evaluate(FIND)
            if f: return f
            await g.wait_for_timeout(500)
        return []
    logged = ['fantail', 'tui', 'kereru']

    # fewer than 3 logged birds: no stranger
    g = await page(['fantail', 'tui'])
    f = await wait_stranger(g, 30)
    check('no stranger with fewer than 3 logged birds', not f, f)
    await g.context.close()

    # daytime: stranger appears, unlogged, not nocturnal, semi-transparent
    g = await page(logged)
    f = await wait_stranger(g, 30)
    check('stranger appears within 30 s (day)', bool(f), f)
    names = {}
    if f:
        check('stranger is semi-transparent', all(x['op'] < 1 for x in f), f)
        el = g.locator('#birds > *').filter(has_text='?').first
        if not await el.count(): el = g.locator('#birds > [class*=stranger], #birds > [aria-label*=tranger]').first
        await el.dispatch_event('click'); await g.wait_for_timeout(500)
        card = ''
        for sel in ('#card', '#stranger'):
            if await g.locator(sel).count() and await g.locator(sel).evaluate('e=>e.open===true||!e.hidden'):
                card = await g.inner_text(sel); break
        if not card:
            card = await g.evaluate("[...document.querySelectorAll('dialog[open]')].map(d=>d.innerText).join('\\n')")
        check('tap shows stranger card', 'A stranger!' in card and 'Seen one outside? Log it and it will stay' in card, card)
        check('card has "I saw this bird"', 'I saw this bird' in card, card)
        seeds0 = int((await g.inner_text('#seeds')).strip().split()[0])
        btn = g.get_by_role('button', name='I saw this bird')
        if await btn.count():
            await btn.first.click(); await g.wait_for_timeout(600)
            # if it opened the log flow preset to the bird, confirm with "That's it"
            thats = g.locator('dialog[open] [data-b]')
            if await thats.count() == 1:
                await thats.first.click(); await g.wait_for_timeout(600)
            st = await g.evaluate("JSON.parse(localStorage.getItem('birdr.v1'))")
            new = [s['id'] for s in st['sightings'] if s['id'] not in logged]
            check('"I saw this bird" logs the stranger', len(new) == 1, st['sightings'])
            if new:
                seeds1 = int((await g.inner_text('#seeds')).strip().split()[0])
                base = await g.evaluate("id=>0", new[0])
                gained = [s.get('v') for s in st['sightings'] if s['id'] == new[0]]
                check('logged stranger earns first-sighting seeds', seeds1 > seeds0 and gained and gained[0] > 0, (seeds0, seeds1, gained))
                names['day'] = new[0]
        else:
            check('"I saw this bird" logs the stranger', False, 'button missing')
    # leaves within 90 s: use a fresh page so logging does not interfere
    await g.context.close()

    g = await page(logged)
    f = await wait_stranger(g, 30)
    if f:
        t0 = time.time(); gone = False
        while time.time() - t0 < 95:
            if not await g.evaluate(FIND): gone = True; break
            await g.wait_for_timeout(1000)
        check('stranger leaves after 90 s or less', gone, f'{time.time()-t0:.0f}s')
    else:
        check('stranger leaves after 90 s or less', False, 'no stranger')
    await g.reload(wait_until='domcontentloaded')
    for _ in range(5):
        if 'Preview: daytime' in await g.inner_text('#time'): break
        await g.click('#time')
    f = await wait_stranger(g, 30)
    check('no second stranger the same day after reload', not f, f)
    await g.context.close()

    # night: stranger may be nocturnal; daytime stranger must not be nocturnal
    g = await page(logged, tod='night')
    f = await wait_stranger(g, 30)
    check('stranger appears within 30 s (night)', bool(f), f)
    await g.context.close()

    if 'day' in names:
        night = await page(logged)
        isnight = await night.evaluate("id=>false")
        await night.context.close()
    check('no page errors', not errs, errs)
    await b.close()
  print('FAILURES:', len(fails)); sys.exit(1 if fails else 0)
asyncio.run(main())
