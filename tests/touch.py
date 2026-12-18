import pathlib
import asyncio,json,time
from playwright.async_api import async_playwright
from PIL import Image
U=(pathlib.Path(__file__).resolve().parent.parent/'index.html').as_uri(); D=86400000; now=int(time.time()*1000)
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(channel='chrome');errs=[];ims=[]
    c=await b.new_context(viewport={'width':390,'height':780},has_touch=True,is_mobile=True); g=await c.new_page(); g.on('pageerror',lambda e:errs.append(str(e)))
    await g.goto(U,wait_until='domcontentloaded')
    ids=['fantail','tui','kereru','pukeko','ruru']; st={'sightings':[{'id':i,'at':now-D*d} for d in range(40,0,-1) for i in ids],'items':[{'i':'lights','x':0,'y':0,'on':True},{'i':'bench','x':236,'y':620,'on':True},{'i':'pond','x':640,'y':690,'on':True}]}
    await g.evaluate("s=>localStorage.setItem('birdr.v1',s)",json.dumps(st)); await g.reload(wait_until='domcontentloaded')
    for _ in range(2): await g.click('#time')
    cdp=await c.new_cdp_session(g)
    async def t(k,pts): await cdp.send('Input.dispatchTouchEvent',{'type':k,'touchPoints':[{'x':x,'y':y,'id':i} for i,(x,y) in enumerate(pts)]})
    vb=lambda:g.evaluate("document.querySelector('#scene').getAttribute('viewBox').split(' ').map(Number).map(Math.round)")
    async def shot(g=g): await g.screenshot(path='t.png'); ims.append(Image.open('t.png').convert('RGB').resize((390,780)) if g.viewport_size['width']==390 else Image.open('t.png').convert('RGB'))
    async def swipe(a,bb,y=300,n=10):
        await t('touchStart',[(a,y)])
        for i in range(1,n+1): await t('touchMove',[(a+(bb-a)*i/n,y)]); await g.wait_for_timeout(16)
        await t('touchEnd',[])
    print('start',await vb()); await swipe(350,60); await g.wait_for_timeout(1500); print('after swipe',await vb(),'card open',await g.evaluate("document.querySelector('#card').open"))
    await g.wait_for_timeout(22000); await shot()
    fps=await g.evaluate("""new Promise(r=>{let n=0,t=performance.now();const f=()=>{n++;performance.now()-t<3000?requestAnimationFrame(f):r(Math.round(n/3))};f();document.querySelector('#goR').click()})"""); print('fps',fps,await vb()); 
    await g.evaluate("document.querySelector('#goR').click()"); await g.wait_for_timeout(1500); await shot(); print('right end',await vb())
    # pinch in then out
    await t('touchStart',[(150,400),(240,400)])
    for i in range(1,11): await t('touchMove',[(150-i*7,400),(240+i*7,400)]); await g.wait_for_timeout(16)
    await t('touchEnd',[]); print('pinch in',await vb()); await g.wait_for_timeout(200); await shot()
    for _ in range(2):
        await t('touchStart',[(40,400),(350,400)])
        for i in range(1,11): await t('touchMove',[(40+i*13,400),(350-i*13,400)]); await g.wait_for_timeout(16)
        await t('touchEnd',[])
    print('pinch out',await vb()); await g.wait_for_timeout(1200); await shot()
    # tap a bird that is on screen
    pos=await g.evaluate("""(()=>{for(const e of document.querySelectorAll('.bird')){const r=e.querySelector('.halo').getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;if(x>20&&x<370&&y>80&&y<690&&document.elementFromPoint(x,y)?.closest('.bird'))return [x,y]}})()""")
    print('bird at',pos)
    if pos: await g.touchscreen.tap(*pos); await g.wait_for_timeout(500); print('tap opens card',await g.evaluate("document.querySelector('#card').open")); await g.evaluate("document.querySelector('#card').close()")
    # arrange: drag bench to the right edge, garden should scroll along
    await g.evaluate("document.querySelector('#scene').dispatchEvent(new KeyboardEvent('keydown',{key:'+'}))")
    for _ in range(4): await g.evaluate("document.querySelector('#goL').click()"); await g.wait_for_timeout(700)
    await g.click('#shopb'); await g.click('#arr'); r=await g.locator('[aria-label^="Garden bench"]').bounding_box(); x,y=r['x']+r['width']/2,r['y']+r['height']*.7
    a=await vb(); await t('touchStart',[(x,y)])
    for i in range(1,9): await t('touchMove',[(x+(375-x)*i/8,y)]); await g.wait_for_timeout(16)
    await g.wait_for_timeout(1500); await t('touchEnd',[]); print('edge drag',a,await vb(),await g.evaluate("JSON.parse(localStorage.getItem('birdr.v1')).items.find(i=>i.i=='bench')")); await g.click('#done')
    await g.evaluate("document.querySelector('#time').click()"); await g.evaluate("document.querySelector('#time').click()"); await g.evaluate("document.querySelector('#goR').click()"); await g.wait_for_timeout(9000); await shot()
    print('birds',await g.locator('.bird').count(),'labels',await g.evaluate("['goL','goR'].map(i=>document.getElementById(i).getAttribute('aria-label')+' '+document.getElementById(i).hidden)"))
    o=Image.new('RGB',(390*3,1560))
    for i,x in enumerate(ims):o.paste(x,(i%3*390,i//3*780))
    o.save('e.png')
    await g.close(); c=await b.new_context(viewport={'width':1280,'height':760}); g=await c.new_page(); g.on('pageerror',lambda e:errs.append(str(e))); await g.goto(U,wait_until='domcontentloaded'); await g.evaluate("s=>localStorage.setItem('birdr.v1',s)",json.dumps(st)); await g.reload(wait_until='domcontentloaded'); await g.wait_for_timeout(25000); await g.screenshot(path='wide.png')
    print('errors',errs); await b.close()
asyncio.run(main())
