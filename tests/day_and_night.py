import pathlib
import asyncio,json,time
from playwright.async_api import async_playwright
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(channel='chrome');g=await b.new_page(viewport={'width':1280,'height':760});errs=[];g.on('pageerror',lambda e:errs.append(str(e)))
    await g.goto((pathlib.Path(__file__).resolve().parent.parent/'index.html').as_uri(),wait_until='domcontentloaded')
    import re;ids=re.findall(r"^  id:'(\w+)'",open(pathlib.Path(__file__).resolve().parent.parent/'index.html').read(),re.M)
    await g.evaluate("s=>localStorage.setItem('birdr.v1',s)",json.dumps({'sightings':[{'id':i,'at':int(time.time()*1000)-86400000} for i in ids]}));await g.reload(wait_until='domcontentloaded')
    for w in ('daytime','night'):
        for _ in range(5):
            if 'Preview: '+w in await g.inner_text('#time'): break
            await g.click('#time')
        await g.wait_for_timeout(40000)
        print(w,await g.evaluate("[...document.querySelectorAll('.bird')].map(x=>x.getAttribute('aria-label').split(',')[0])"))
    await g.screenshot(path='night.png');print(errs);await b.close()
asyncio.run(main())
