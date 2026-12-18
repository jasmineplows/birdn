import pathlib
import asyncio,json,time
from playwright.async_api import async_playwright
from PIL import Image
U=(pathlib.Path(__file__).resolve().parent.parent/'index.html').as_uri(); D=86400000; now=int(time.time()*1000)
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(channel='chrome'); ims=[];errs=[]
    async def page(store=None,w=390):
        c=await b.new_context(viewport={'width':w,'height':780}); g=await c.new_page(); g.on('pageerror',lambda e:errs.append(str(e)))
        await g.goto(U,wait_until='domcontentloaded')
        if store: await g.evaluate("s=>localStorage.setItem('birdr.v1',s)",json.dumps(store)); await g.reload(wait_until='domcontentloaded')
        return g
    async def shot(g): await g.screenshot(path='t.png'); ims.append(Image.open('t.png').copy())
    seeds=lambda g:g.inner_text('#seeds')
    async def logb(g,i):
        await g.click('#saw')
        for _ in range(4): await g.click('#unsure')
        await g.click('#none'); await g.locator('.tiles .tile').nth(i).click(); await g.wait_for_timeout(300)
    async def tod(g,w):
        for _ in range(5):
            if w in await g.inner_text('#time'): return
            await g.click('#time')
    g=await page(); out=[await seeds(g)]
    for i in (0,0,4): await logb(g,i); out.append(await seeds(g))
    print('earn 0,40,42,122:',out)
    await g.click('#shopb'); await g.wait_for_timeout(400); await shot(g)
    await g.click('[data-buy=flowers]'); await g.wait_for_timeout(400); print('after flowers 92:',await seeds(g)) 
    bx=await g.locator('[aria-label^=Flower]').bounding_box(); x,y=bx['x']+bx['width']/2,bx['y']+bx['height']/2
    await g.mouse.move(x,y); await g.mouse.down(); await g.mouse.move(x+60,y+30,steps=5); await g.wait_for_timeout(100); await shot(g); await g.mouse.up()
    st=lambda: g.evaluate("JSON.parse(localStorage.getItem('birdr.v1')).items")
    print('moved',await st()); await g.click('#done')
    await g.reload(wait_until='domcontentloaded'); print('reload',await seeds(g),await g.locator('.item').count())
    await g.click('#shopb'); await g.click('#arr'); await g.locator('[aria-label^=Flower]').dispatch_event('pointerdown',{'pointerId':1,'clientX':1,'clientY':1}); await g.evaluate("dispatchEvent(new PointerEvent('pointerup',{pointerId:1}))"); await g.click('#away'); print('away',await g.locator('.item').count()); await g.click('#done')
    await g.click('#shopb'); await g.click('[data-put=flowers]'); print('back',await g.locator('.item').count(),await seeds(g)); await g.click('#done')
    # old save (no items) plus lots of history; buy everything
    ids=['fantail','tui','kereru','pukeko','ruru']; old={'sightings':[{'id':i,'at':now-D*d} for d in range(40,0,-1) for i in ids]}
    g=await page(old); await tod(g,'Preview: daytime'); print('old save seeds (260+39*65=2795):',await seeds(g))
    for i in ['stones','flowers','table','lamps','nectar','gnome','lights','bench','house','cabbage','pond']:
        await g.click('#shopb'); await g.click(f'[data-buy={i}]'); 
        if i!='lights': await g.click('#done')
    print('after all, spent 880:',await seeds(g))
    used=set()
    for _ in range(34):
        await g.wait_for_timeout(1000)
    await shot(g); await g.click('#shopb'); await g.wait_for_timeout(350); await shot(g); await g.click('#shutshop')
    await tod(g,'Preview: night'); await g.wait_for_timeout(9000); await shot(g)
    g=await page(old,360); print('360 overflow',await g.evaluate("document.documentElement.scrollWidth"), await g.evaluate("[...document.querySelectorAll('#top>*,#acts>*')].map(e=>{const r=e.getBoundingClientRect();return [e.id,Math.round(r.left),Math.round(r.right),Math.round(r.height)]})")); await shot(g)
    o=Image.new('RGB',(390*3,1560))
    for i,x in enumerate(ims):o.paste(x,(i%3*390,i//3*780))
    o.save('d.png'); print('errors',errs); await b.close()
asyncio.run(main())
