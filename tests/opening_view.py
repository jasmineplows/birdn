import pathlib
import asyncio,json,time
from playwright.async_api import async_playwright
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(channel='chrome');errs=[]
    for w,beach in ((390,0),(390,1),(720,0),(1280,0)):
        g=await (await b.new_context(viewport={'width':w,'height':780})).new_page();g.on('pageerror',lambda e:errs.append(str(e)))
        await g.goto((pathlib.Path(__file__).resolve().parent.parent/'index.html').as_uri(),wait_until='domcontentloaded')
        await g.evaluate("s=>localStorage.setItem('birdr.v1',s)",json.dumps({'sightings':[{'id':i,'at':int(time.time()*1000)} for i in ('fantail','tui','pukeko')],'items':[{'i':'beach','x':0,'y':0,'on':True}] if beach else []}))
        await g.reload(wait_until='domcontentloaded');await g.wait_for_timeout(500)
        vb=lambda:g.evaluate("document.querySelector('#scene').getAttribute('viewBox')")
        a=await vb();print(w,beach,a,'left',await g.is_visible('#goL'),'right',await g.is_visible('#goR'))
        if w==390:
            for d in (200,-400):
                await g.mouse.move(195,300);await g.mouse.down();await g.mouse.move(195+d/2,300,steps=8);await g.wait_for_timeout(120);await g.mouse.up();print('  drag',d/2,await vb())
            if not beach: await g.wait_for_timeout(7000);await g.screenshot(path='mid.png')
    print(errs);await b.close()
asyncio.run(main())
