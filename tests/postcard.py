import pathlib, asyncio, json, time, sys, subprocess, datetime, re
from playwright.async_api import async_playwright
from PIL import Image
ROOT = pathlib.Path(__file__).resolve().parent.parent
U = (ROOT / 'index.html').as_uri()
OUT = pathlib.Path('/tmp/birdn-postcard'); OUT.mkdir(exist_ok=True)
now = int(time.time() * 1000); D = 86400000
fails = []
def check(name, ok, detail=''):
    print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else f'  -> {detail}'))
    if not ok: fails.append(name)

def ocr(path):
    return subprocess.run(['tesseract', str(path), '-', '--psm', '6'], capture_output=True, text=True).stdout

def footer_crop(path):
    im = Image.open(path).convert('RGB'); w, h = im.size
    c = im.crop((0, int(h * 0.8), w, h)); c = c.resize((c.width * 2 // 1, c.height * 2))
    p = str(path) + '.footer.png'; c.save(p); return p, im

async def main():
  async with async_playwright() as p:
    b = await p.chromium.launch(channel='chrome'); errs = []
    async def page(store, share=False):
        c = await b.new_context(viewport={'width': 390, 'height': 780}, accept_downloads=True)
        if share:
            await c.add_init_script("""window.__shared=[];navigator.canShare=()=>true;navigator.share=async d=>{window.__shared.push((d.files||[]).map(f=>({type:f.type,size:f.size,name:f.name})));
              const f=(d.files||[])[0];f.arrayBuffer().then(a=>{let s='';for(const x of new Uint8Array(a))s+=String.fromCharCode(x);window.__sharedB64=btoa(s)})};""")
        g = await c.new_page(); g.on('pageerror', lambda e: errs.append(str(e)))
        await g.goto(U, wait_until='domcontentloaded')
        await g.evaluate("s=>{localStorage.setItem('birdr.v1',s);localStorage.setItem('birdr.welcome','1')}", json.dumps(store))
        await g.reload(wait_until='domcontentloaded')
        return g
    async def tod(g, w):
        for _ in range(5):
            if ('Preview: ' + w) in await g.inner_text('#time'): return
            await g.click('#time')
    async def postcard(g, name, share=False):
        await g.click('#bookb'); await g.wait_for_timeout(400)
        btn = g.locator('#book').get_by_role('button', name=re.compile('postcard', re.I))
        if not await btn.count():
            return None, 'no Postcard button in the Book'
        path = OUT / f'{name}.png'
        if share:
            await btn.first.click(); await g.wait_for_function('window.__sharedB64', timeout=8000)
            import base64; path.write_bytes(base64.b64decode(await g.evaluate('window.__sharedB64'))); return path, 'share'
        try:
            async with g.expect_download(timeout=8000) as dl:
                await btn.first.click()
            await (await dl.value).save_as(path)
            return path, 'download'
        except Exception:
            return None, 'no download'

    garden = {'sightings': [{'id': 'fantail', 'at': now - D * 3}, {'id': 'tui', 'at': now - D * 2}, {'id': 'kereru', 'at': now - D}],
              'items': [{'i': 'flowers', 'x': 300, 'y': 600, 'on': True}, {'i': 'stones', 'x': 500, 'y': 640, 'on': True}]}
    g = await page(garden)
    await tod(g, 'daytime'); await g.wait_for_timeout(9000)
    path, how = await postcard(g, 'day')
    check('Postcard button in Book gives a PNG', path is not None, how)
    today = datetime.date.today()
    if path:
        im = Image.open(path)
        check('PNG is 1080x1350 or larger', im.size[0] >= 1080 and im.size[1] >= 1350 and im.format == 'PNG', (im.format, im.size))
        fp, _ = footer_crop(path); txt = ocr(fp); print('footer OCR:', ' '.join(txt.split()))
        low = ' '.join(txt.split()).lower()
        check('footer: My Birdn garden', 'my birdn garden' in low, low)
        check('footer: 3 of 49 NZ birds', re.search(r'3\s*of\s*49', low) is not None, low)
        check("footer: today's date", f'{today.day} {today.strftime("%b").lower()}' in low or today.strftime('%d/%m/%Y') in low, low)
        check('footer: newest species (Kererū)', 'kerer' in low, low)
        # garden content: compare colours of the postcard's upper part with a plain sky; birds/items add non-sky pixels
        rgb = im.convert('RGB'); w, h = im.size
        sky = rgb.getpixel((w // 2, int(h * 0.05)))
        def is_sky(px): return px[2] > 180 and px[2] > px[0] + 30 and px[1] > px[0]
        top = [rgb.getpixel((x, y)) for y in range(0, int(h * 0.25), 8) for x in range(0, w, 8)]
        frac = sum(is_sky(px) for px in top) / len(top)
        check('daytime postcard shows blue sky in its upper portion', frac > 0.4, round(frac, 2))
        diff = sum(1 for y in range(int(h * 0.3), int(h * 0.8), 6) for x in range(0, w, 6) if sum(abs(a - c) for a, c in zip(rgb.getpixel((x, y)), sky)) > 60)
        check('postcard shows the garden (ground, items, birds)', diff > 200, diff)
    await g.context.close()

    # night
    g = await page(garden)
    await tod(g, 'night'); await g.wait_for_timeout(9000)
    path, how = await postcard(g, 'night')
    check('night postcard produced', path is not None, how)
    if path:
        im = Image.open(path).convert('RGB'); w, h = im.size
        sky = im.getpixel((w // 2, int(h * 0.04)))
        check('night preview gives a night sky', sum(sky) < 260 and sky[2] >= sky[0], sky)
    await g.context.close()

    # zero birds
    g = await page({'sightings': []})
    path, how = await postcard(g, 'zero')
    check('postcard works with 0 logged birds', path is not None, how)
    if path:
        fp, _ = footer_crop(path); txt = ' '.join(ocr(fp).split()).lower(); print('zero OCR:', txt)
        check('footer: 0 of 49', 'my birdn garden' in txt and re.search(r'0\s*of\s*49', txt) is not None, txt)
    await g.context.close()

    # phone share path
    g = await page(garden, share=True)
    await tod(g, 'daytime'); await g.wait_for_timeout(3000)
    path, how = await postcard(g, 'share', share=True)
    check('uses navigator.share', how == 'share', how)
    if how == 'share':
        shared = await g.evaluate('window.__shared')
        check('shared file is image/png', shared and shared[0] and shared[0][0]['type'] == 'image/png', shared)
        im = Image.open(path)
        check('shared PNG is a valid 1080x1350 image', im.format == 'PNG' and im.size == (1080, 1350), (im.format, im.size))
    await g.context.close()
    check('no page errors', not errs, errs)
    await b.close()
  print('FAILURES:', len(fails)); sys.exit(1 if fails else 0)
asyncio.run(main())
