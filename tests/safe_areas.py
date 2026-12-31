"""Acceptance: viewport-fit=cover plus safe-area insets keep the header and bottom controls clear of the
notch/Dynamic Island and home bar, and a Privacy link to https://birdn.netlify.app/privacy.html exists.
Insets are emulated with Chrome's Emulation.setSafeAreaInsetsOverride (top 59, bottom 34, like an iPhone with Dynamic Island).
Run: /workspace/birdn-feedback/venv/bin/python3 tests/safe_areas.py"""
import pathlib, asyncio
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
U = (ROOT / 'index.html').as_uri()
TOP, BOTTOM = 59, 34
W, H = 390, 780
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))

async def main():
    html = (ROOT / 'index.html').read_text()
    check('viewport meta includes viewport-fit=cover', 'viewport-fit=cover' in html)

    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        g = await (await b.new_context(viewport={'width': W, 'height': H})).new_page()
        errs = []
        g.on('pageerror', lambda e: errs.append(str(e)))
        c = await g.context.new_cdp_session(g)
        await c.send('Emulation.setSafeAreaInsetsOverride', {'insets': {'top': TOP, 'bottom': BOTTOM, 'left': 0, 'right': 0}})
        await g.goto(U, wait_until='load')
        await g.evaluate("() => localStorage.setItem('birdr.welcome', '1')")
        await g.reload(wait_until='load')
        await g.wait_for_timeout(500)
        probe = await g.evaluate("""() => { const d = document.createElement('div'); d.style.cssText = 'position:fixed;top:env(safe-area-inset-top);bottom:env(safe-area-inset-bottom)';
            document.body.appendChild(d); const r = d.getBoundingClientRect(); d.remove(); return [r.top, innerHeight - r.bottom] }""")
        check('emulated insets are active (top 59, bottom 34)', probe == [TOP, BOTTOM], str(probe))

        for sel in ('#top h1', '#seeds', '#sound', '#time'):
            box = await g.locator(sel).bounding_box()
            check(f'{sel} is below the top inset ({TOP}px)', box is not None and box['y'] >= TOP, str(box))
        for sel in ('#saw', '#bookb', '#shopb', '#btnFeedback', '#btnHow'):
            box = await g.locator(sel).bounding_box()
            check(f'{sel} is above the bottom inset ({BOTTOM}px)', box is not None and box['y'] + box['height'] <= H - BOTTOM, str(box))

        header_bottom = max([(await g.locator(sel).bounding_box())['y'] + (await g.locator(sel).bounding_box())['height']
                             for sel in ('#top h1', '#seeds', '#sound', '#time')])
        await g.evaluate("""() => { document.getElementById('welcome').hidden = false;
            const t = document.getElementById('toast'); t.textContent = 'Drag to look around, pinch to zoom'; t.classList.add('on'); }""")
        await g.wait_for_timeout(500)
        for sel in ('#welcome', '#toast'):
            box = await g.locator(sel).bounding_box()
            check(f'{sel} is below the header', box is not None and box['y'] >= header_bottom, f'{box}, header bottom {header_bottom}')
        await g.evaluate("() => { document.getElementById('welcome').hidden = true; }")

        link = g.locator('a[href="https://birdn.netlify.app/privacy.html"]')
        n = await link.count()
        check('Privacy link to https://birdn.netlify.app/privacy.html exists', n >= 1, str(n))
        if n:
            if not await link.first.is_visible():
                await g.click('#btnHow')
                await g.wait_for_timeout(300)
            check('Privacy link is reachable (visible, or visible in How to play)', await link.first.is_visible())
            check('Privacy link text says Privacy', 'privacy' in (await link.first.inner_text()).lower(), await link.first.inner_text())
        if n and await link.first.is_visible():
            box = await link.first.bounding_box()
            check(f'Privacy link is above the bottom inset ({BOTTOM}px)', box is not None and box['y'] + box['height'] <= H - BOTTOM, str(box))
        check('no page errors', not errs, str(errs))
        await b.close()
    print(f'{len(passed)} passed, {len(failed)} failed')
    raise SystemExit(1 if failed else 0)

asyncio.run(main())
