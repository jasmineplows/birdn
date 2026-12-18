import pathlib
import asyncio,json,time,re
from playwright.async_api import async_playwright
from PIL import Image
U=(pathlib.Path(__file__).resolve().parent.parent/'index.html').as_uri();D=86400000;now=int(time.time()*1000)
ids=re.findall(r"^  id:'(\w+)'",open(pathlib.Path(__file__).resolve().parent.parent/'index.html').read(),re.M)
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(channel='chrome');errs=[]
    async def page(w,h,store):
        g=await (await b.new_context(viewport={'width':w,'height':h})).new_page();g.on('pageerror',lambda e:errs.append(str(e)));await g.goto(U,wait_until='domcontentloaded')
        await g.evaluate("s=>localStorage.setItem('birdr.v1',s)",json.dumps(store));await g.reload(wait_until='domcontentloaded');return g
    S=[{'id':i,'at':now-D*d} for d in range(12,0,-1) for i in ids]
    async def tod(g,w):
        for _ in range(5):
            if 'Preview: '+w in await g.inner_text('#time'): return
            await g.click('#time')
    g=await page(390,780,{'sightings':S[:40]}); print('poor start',await g.inner_text('#seeds'))
    vb=lambda g:g.evaluate("document.querySelector('#scene').getAttribute('viewBox')")
    # affordable order, broke behaviour
    for i in ('beach','statue','treehouse','stream'):
        await g.click('#shopb'); await g.click(f'[data-buy={i}]'); await g.wait_for_timeout(900)
        if await g.is_visible('#done'): await g.click('#done')
        print(i,await g.inner_text('#seeds'),await vb(g))
    await g.click('#shopb'); print('can afford now',await g.evaluate("[...document.querySelectorAll('[data-buy]')].filter(x=>!x.disabled).map(x=>x.dataset.buy)"),await g.locator('.goods h3').all_inner_texts())
    await g.click('[data-go=beach]'); await g.wait_for_timeout(1200); await tod(g,'daytime')
    # log a non-water bird while looking at the beach: must land in view
    await g.click('#saw')
    for _ in range(4): await g.click('#unsure')
    await g.click('#none'); await g.click('[data-b=tui]'); await g.wait_for_timeout(5000)
    print('tui in view',await g.evaluate("(()=>{const r=[...document.querySelectorAll('.bird')].filter(x=>x.getAttribute('aria-label').startsWith('Tūī')).map(x=>x.querySelector('.halo').getBoundingClientRect().x|0);return r})()"))
    await g.wait_for_timeout(6000); await g.screenshot(path='b1.png')
    await g.reload(wait_until='domcontentloaded'); await g.click('#shopb'); print('after reload go-there',await g.locator('[data-go]').count()); await g.click('[data-off=stream]'); print('stream off',await g.evaluate("document.querySelector('#stream').style.display")); await g.click('#shutshop')
    g=await page(1280,760,{'sightings':S}); print('rich',await g.inner_text('#seeds')); await tod(g,'daytime')
    pos={'treehouse':900,'stream':None,'toetoe':330,'toadstools':420,'rug':300,'fire':780,'boat':1500,'fountain':1060,'glass':240,'statue':1120,'swing':None,'worms':None,'beach':None}
    for i,x in pos.items():
        await g.click('#shopb'); await g.click(f'[data-buy={i}]'); await g.wait_for_timeout(250)
        if await g.is_visible('#done'): await g.click('#done')
    await g.evaluate("""p=>{const j=JSON.parse(localStorage.getItem('birdr.v1'));for(const i of j.items)if(p[i.i])i.x=p[i.i];localStorage.setItem('birdr.v1',JSON.stringify(j))}""",pos); await g.reload(wait_until='domcontentloaded'); await tod(g,'daytime')
    await g.click('#shopb'); await g.wait_for_timeout(400); await g.set_viewport_size({'width':480,'height':2900}); await g.wait_for_timeout(300); await g.screenshot(path='shop.png'); await g.set_viewport_size({'width':1280,'height':760}); await g.click('#shutshop')
    await g.wait_for_timeout(55000); await g.screenshot(path='b2.png'); print('birds',await g.locator('.bird').count(),'fps',await g.evaluate("new Promise(r=>{let n=0,t=performance.now();const f=()=>{n++;performance.now()-t<3000?requestAnimationFrame(f):r(Math.round(n/3))};f()})"))
    await g.evaluate("document.querySelector('#goR').click()"); await g.wait_for_timeout(1500); await g.screenshot(path='b3.png'); print('at beach',await g.evaluate("[...document.querySelectorAll('.bird')].filter(x=>{const r=x.getBoundingClientRect();return r.x>600&&r.x<1280}).map(x=>x.getAttribute('aria-label').split(',')[0])"))
    await tod(g,'night'); await g.wait_for_timeout(3000); await g.screenshot(path='b4.png'); await g.evaluate("document.querySelector('#goL').click()"); await g.wait_for_timeout(1500); await g.screenshot(path='b5.png')
    print('errors',errs);await b.close()
  o=Image.new('RGB',(2560,1520))
  for i in range(2,6):o.paste(Image.open(f'b{i}.png'),((i-2)%2*1280,(i-2)//2*760))
  o.save('b.png')
asyncio.run(main())
