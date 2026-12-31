import pathlib, asyncio, json, time, sys
from playwright.async_api import async_playwright
U = (pathlib.Path(__file__).resolve().parent.parent / 'index.html').as_uri()
D = 86400000
now = int(time.time() * 1000)
TELL = 'Shiny and dark, with two white tufts at its throat.'
FACT = 'A tūī will sometimes travel more than ten kilometres in a day to reach good nectar.'
fails = []
def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f'  -> {detail}'))
    if not ok: fails.append(name)

async def main():
  async with async_playwright() as p:
    b = await p.chromium.launch(channel='chrome'); errs = []
    async def page(days, same_day=1):
        c = await b.new_context(viewport={'width': 390, 'height': 780})
        g = await c.new_page(); g.on('pageerror', lambda e: errs.append(str(e)))
        await g.goto(U, wait_until='domcontentloaded')
        st = {'sightings': [{'id': 'tui', 'at': now - D * d - k * 60000} for d in days for k in range(same_day)]}
        await g.evaluate("s=>{localStorage.setItem('birdr.v1',s);localStorage.setItem('birdr.welcome','1')}", json.dumps(st))
        await g.reload(wait_until='domcontentloaded')
        for _ in range(5):
            if 'daytime' in await g.inner_text('#time'): break
            await g.click('#time')
        bird = g.locator('#birds .bird[aria-label^="Tūī"]').first
        await bird.wait_for(state='attached', timeout=30000)
        await g.wait_for_timeout(6000)
        return g, bird
    async def card(g, bird):
        await bird.dispatch_event('click')
        await g.wait_for_timeout(400)
        return await g.inner_text('#cardin'), await g.locator('#cardin p').all_inner_texts()

    g, bird = await page([1])
    t, _ = await card(g, bird)
    check('first sighting: 1 filled heart', t.count('♥') == 1 and t.count('♡') == 2, t)
    check('first sighting: "See it on 2 more days"', 'See it on 2 more days' in t, t)
    check('first sighting: no "How to spot it"', 'How to spot it' not in t, t)
    await g.context.close()

    g, bird = await page([1], same_day=4)
    t, _ = await card(g, bird)
    check('4 sightings on one day count as one day', t.count('♥') == 1 and 'Friend' not in t, t)
    await g.context.close()

    g, bird = await page([1, 2, 3])
    t, paras3 = await card(g, bird)
    check('3 days: 2 filled hearts', t.count('♥') == 2 and t.count('♡') == 1, t)
    check('3 days: Friend label', 'Friend' in t and 'Best friend' not in t, t)
    check('3 days: How to spot it + tell', 'How to spot it' in t and TELL in t, t)
    await g.context.close()

    g, bird = await page([1, 2, 3, 4, 5, 6, 7])
    ring = await g.evaluate(r"""()=>[...document.querySelectorAll('#birds .bird[aria-label^="Tūī"] *')].some(e=>{
        const s=getComputedStyle(e); const gold=c=>{const m=c.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/); if(!m) return false;
        const [r,g,b]=[+m[1],+m[2],+m[3]]; return r>=200&&g>=150&&g<=225&&b<=120&&r>g};
        return gold(s.stroke)||gold(s.fill)||(s.borderTopStyle!=='none'&&gold(s.borderTopColor))})""")
    check('7 days: gold ring on the perched Tūī', ring)
    t, paras7 = await card(g, bird)
    check('7 days: 3 filled hearts', t.count('♥') == 3 and t.count('♡') == 0, t)
    check('7 days: Best friend label', 'Best friend' in t, t)
    check('7 days: How to spot it kept', 'How to spot it' in t, t)
    known = set(x.strip() for x in paras3)
    new = [x.strip() for x in paras7 if x.strip() and x.strip() not in known and x.strip() != FACT and not x.startswith('Call:') and not x.startswith('First seen')]
    check('7 days: a new second fact on the card', len(new) >= 1, paras7)
    await g.context.close()
    check('no page errors', not errs, errs)
    await b.close()
  print('FAILURES:', len(fails)); sys.exit(1 if fails else 0)
asyncio.run(main())
