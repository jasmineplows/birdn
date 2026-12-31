#!/usr/bin/env python3
"""Regenerate Birdn's iOS app icon and launch screen from the game's own SVG art.

The bird is drawn by index.html's own birdArt() function, so the icon always
matches the game. Needs Playwright + Chrome and Pillow (same as the tests).

    python3 ios-assets/make-art.py            # writes icon + splash PNGs
    python3 ios-assets/make-art.py --preview  # also writes a few candidate birds

Outputs (all RGB, no alpha):
    ios-assets/icon-1024.png                      source icon
    ios-assets/splash-2732.png                    source launch image
    ios/App/App/Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png
    ios/App/App/Assets.xcassets/Splash.imageset/splash-2732x2732*.png
"""
import asyncio, io, pathlib, shutil, sys
from playwright.async_api import async_playwright
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / 'ios-assets'
XC = ROOT / 'ios' / 'App' / 'App' / 'Assets.xcassets'
BIRD = 'fantail'

SKY = '#62bfe8'
HILL_A, HILL_B = '#a9d8c6', '#74bd9c'
LAWN_TOP, LAWN_BOTTOM = '#9ed36a', '#5faa55'
# The bits of the game's CSS that shape a perched bird (closed eyes/raised wing
# hidden, tail feathers spread; the fantail fans its tail as in the game).
STYLE = ('.lid,.zz,.up{opacity:0}.tail{--s:3.4deg}.fan .tail{--s:17deg}'
         '.tail path{transform:rotate(calc(var(--i)*var(--s)))}')


def bird_g(art, box, x, y, scale):
    """Place a birdArt() drawing (viewBox `box`) centred at x,y."""
    bx, by, bw, bh = map(float, box.split())
    cx, cy = bx + bw / 2, by + bh / 2
    return f'<g transform="translate({x} {y}) scale({scale}) translate({-cx} {-cy})">{art}</g>'


def icon_svg(art, box):
    # 1024 square, flat sky, big sun, two hills, lawn, bird perched in the middle.
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">
  <defs><linearGradient id="lawn" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{LAWN_TOP}"/><stop offset="1" stop-color="{LAWN_BOTTOM}"/></linearGradient></defs>
  <rect width="1024" height="1024" fill="{SKY}"/>
  <circle cx="770" cy="250" r="150" fill="#fff3b8" opacity=".5"/><circle cx="770" cy="250" r="100" fill="#fff0a3"/>
  <path d="M-20 700Q180 600 380 650T760 610T1044 640V1044H-20Z" fill="{HILL_A}"/>
  <path d="M-20 770Q220 700 460 740T1044 720V1044H-20Z" fill="{HILL_B}"/>
  <path d="M-20 840Q300 800 560 830T1044 820V1044H-20Z" fill="url(#lawn)"/>
  {bird_g(art, box, 530, 575, 6.8)}
</svg>'''


def splash_svg(art, box):
    # 2732 square; iPhones crop the sides (scaleAspectFill), so everything that
    # matters sits within the centre ~1000px column, and the scenery spans the width.
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="2732" height="2732" viewBox="0 0 2732 2732">
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{SKY}"/><stop offset=".6" stop-color="#d3f3ee"/></linearGradient>
    <linearGradient id="lawn" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{LAWN_TOP}"/><stop offset="1" stop-color="{LAWN_BOTTOM}"/></linearGradient>
  </defs>
  <rect width="2732" height="2732" fill="url(#sky)"/>
  <circle cx="1640" cy="860" r="130" fill="#fff3b8" opacity=".5"/><circle cx="1640" cy="860" r="88" fill="#fff0a3"/>
  <g fill="#fff" opacity=".85">
    <path d="M1080 1060a60 60 0 0 1 111-27 51 51 0 0 1 90 27q24 36-24 36H1092q-48 0-12-36Z"/>
    <path d="M300 900a60 60 0 0 1 111-27 51 51 0 0 1 90 27q24 36-24 36H312q-48 0-12-36Z"/>
    <path d="M2200 820a60 60 0 0 1 111-27 51 51 0 0 1 90 27q24 36-24 36H2212q-48 0-12-36Z"/>
  </g>
  <path d="M-40 1660Q300 1480 640 1570T1300 1500T1960 1580T2772 1520V2772H-40Z" fill="{HILL_A}"/>
  <path d="M-40 1760Q400 1600 860 1680T1700 1650T2772 1660V2772H-40Z" fill="{HILL_B}"/>
  <path d="M-40 1880Q700 1800 1366 1860T2772 1850V2772H-40Z" fill="url(#lawn)"/>
  <path d="M-40 2200Q600 2080 1366 2220T2772 2180V2772H-40Z" fill="#4f9a50" opacity=".35"/>
  {bird_g(art, box, 1390, 1560, 6.6)}
</svg>'''


async def render(page, svg, size):
    await page.set_viewport_size({'width': size, 'height': size})
    await page.set_content(f'<html><head><style>{STYLE}</style></head><body style="margin:0;background:{SKY}">{svg}</body></html>')
    png = await page.screenshot(clip={'x': 0, 'y': 0, 'width': size, 'height': size})
    return Image.open(io.BytesIO(png)).convert('RGB')


async def main():
    preview = '--preview' in sys.argv
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        game = await b.new_page()
        # The game's script is one block scope; expose BIRDS/birdArt on an
        # in-memory copy only (index.html on disk is never modified).
        html = (ROOT / 'index.html').read_text()
        cut = html.rindex('}\n</script>')
        html = html[:cut] + 'window.__birdn={BIRDS,birdArt};\n' + html[cut:]
        await game.set_content(html, wait_until='domcontentloaded')
        get = "id=>{const {BIRDS,birdArt}=window.__birdn,b=BIRDS.find(x=>x.id===id);return [`<g class=\"${b.sign==='fan'?'fan':''}\">${birdArt(b)}</g>`, b.box||'-60 -74 108 82']}"
        page = await b.new_page()
        if preview:
            ids = await game.evaluate("window.__birdn.BIRDS.map(b=>b.id)")
            for bid in ids[:12]:
                art, box = await game.evaluate(get, bid)
                (await render(page, icon_svg(art, box), 1024)).resize((256, 256)).save(ASSETS / f'preview-{bid}.png')
        art, box = await game.evaluate(get, BIRD)
        icon = await render(page, icon_svg(art, box), 1024)
        splash = await render(page, splash_svg(art, box), 2732)
        await b.close()
    ASSETS.mkdir(exist_ok=True)
    icon.save(ASSETS / 'icon-1024.png', optimize=True)
    splash.save(ASSETS / 'splash-2732.png', optimize=True)
    shutil.copyfile(ASSETS / 'icon-1024.png', XC / 'AppIcon.appiconset' / 'AppIcon-512@2x.png')
    for n in ('splash-2732x2732.png', 'splash-2732x2732-1.png', 'splash-2732x2732-2.png'):
        shutil.copyfile(ASSETS / 'splash-2732.png', XC / 'Splash.imageset' / n)
    print('wrote icon and splash')

asyncio.run(main())
