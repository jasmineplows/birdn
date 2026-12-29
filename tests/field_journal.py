"""Acceptance: Field journal calendar under Book -> Journal.
Run: /workspace/birdn-feedback/venv/bin/python3 tests/field_journal.py"""
import pathlib, asyncio, sys, json, re
from datetime import datetime
from playwright.async_api import async_playwright

U = (pathlib.Path(__file__).resolve().parent.parent / 'index.html').as_uri()
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        errs = []

        async def new_page(store=None):
            ctx = await b.new_context(viewport={'width': 390, 'height': 780})
            g = await ctx.new_page()
            g.on('pageerror', lambda e: errs.append(str(e)))
            await g.goto(U, wait_until='domcontentloaded')
            await g.evaluate("() => localStorage.setItem('birdr.welcome', '1')")
            if store is not None:
                await g.evaluate("s => localStorage.setItem('birdr.v1', s)", json.dumps(store))
            await g.reload(wait_until='domcontentloaded')
            await g.wait_for_timeout(400)
            return ctx, g

        # 1. Seed sightings on 3 different days in the current month
        now = datetime.now()
        y, m = now.year, now.month
        # Pick 3 days in current month <= today (fallback to 1, 2, 3 if early in month)
        d1, d2, d3 = 2, 5, 10
        if now.day < 10:
            d1, d2, d3 = 1, 2, 3
        ts1a = int(datetime(y, m, d1, 9, 15).timestamp() * 1000)
        ts1b = int(datetime(y, m, d1, 14, 30).timestamp() * 1000)
        ts2 = int(datetime(y, m, d2, 11, 0).timestamp() * 1000)
        ts3 = int(datetime(y, m, d3, 16, 45).timestamp() * 1000)

        store = {
            'region': 'nz',
            'sightings': [
                {'id': 'tui', 'at': ts1a, 'v': 40},
                {'id': 'fantail', 'at': ts1b, 'v': 40},
                {'id': 'sparrow', 'at': ts2, 'v': 20},
                {'id': 'kereru', 'at': ts3, 'v': 60},
            ],
        }
        ctx, g = await new_page(store)
        await g.locator('#bookb').click()
        await g.wait_for_timeout(250)

        # Click Journal tab
        jtab = g.locator('#bookin button, #bookin [role="tab"]').filter(has_text=re.compile(r'journal', re.I))
        check('Book has a Journal tab', await jtab.count() > 0)
        if await jtab.count() > 0:
            await jtab.first.click()
            await g.wait_for_timeout(300)

            book_txt = (await g.locator('#bookin').inner_text()).strip()
            check('Header shows "3 birding days"', '3 birding days' in book_txt.lower(), book_txt[:400])
            check('No streak counter or streak text', 'streak' not in book_txt.lower(), book_txt[:400])

            # Count calendar day cells that contain an SVG portrait
            day_cells = await g.evaluate("""() => {
              const cells = [...document.querySelectorAll('#bookin [data-day], #bookin .jday, #bookin .cal-day')];
              return cells.map(c => ({
                day: c.dataset.day || c.dataset.date || '',
                text: c.innerText.trim(),
                hasSvg: !!c.querySelector('svg'),
              }));
            }""")
            marked = [c for c in day_cells if c['hasSvg']]
            check('Exactly 3 days show a bird portrait', len(marked) == 3, f'marked={len(marked)}, total_cells={len(day_cells)}, sample={marked[:5]}')

            # Tap day d1 (which has Tūī +40 and Pīwakawaka +40 -> "+1")
            d1_key = f'{y}{m:02d}{d1:02d}'
            d1_btn = g.locator(f'#bookin [data-day="{d1_key}"], #bookin [data-day="{y}-{m:02d}-{d1:02d}"]')
            if await d1_btn.count() == 0:
                # Fallback: click first marked day button
                d1_btn = g.locator('#bookin button:has(svg)').filter(has_text=re.compile(rf'\b{d1}\b'))
            check('Day cell for day 1 is tappable', await d1_btn.count() > 0)
            if await d1_btn.count() > 0:
                await d1_btn.first.click()
                await g.wait_for_timeout(250)
                detail_txt = (await g.locator('#bookin').inner_text()).strip()
                check('Tapping day 1 lists both Tūī and Pīwakawaka',
                      'tūī' in detail_txt.lower() and 'pīwakawaka' in detail_txt.lower(), detail_txt[-500:])
                check('Tapping day 1 lists seeds (+40)', '+40' in detail_txt or '40' in detail_txt, detail_txt[-500:])

            await g.screenshot(path='/workspace/birdn-pr-screenshots/field-journal.png')

            # Test previous-month arrow
            prev_btn = g.locator('#bookin button[aria-label*="prev" i], #bookin button[aria-label*="previous" i], #bookin #jprev, #bookin button:has-text("‹"), #bookin button:has-text("←")')
            check('Previous-month arrow button exists', await prev_btn.count() > 0)
            if await prev_btn.count() > 0:
                before_hdr = (await g.locator('#bookin').inner_text()).strip()
                await prev_btn.first.click()
                await g.wait_for_timeout(250)
                after_hdr = (await g.locator('#bookin').inner_text()).strip()
                check('Previous-month arrow changes displayed month', before_hdr != after_hdr)
        await ctx.close()

        # 2. eBird imported past days appear on the calendar
        past_day_key = y * 10000 + m * 100 + d2
        store_ebird = {
            'region': 'nz',
            'since': past_day_key,
            'past': {'tui': [past_day_key]},
            'sightings': [],
        }
        ctx2, g2 = await new_page(store_ebird)
        await g2.locator('#bookb').click()
        await g2.wait_for_timeout(250)
        jtab2 = g2.locator('#bookin button, #bookin [role="tab"]').filter(has_text=re.compile(r'journal', re.I))
        if await jtab2.count() > 0:
            await jtab2.first.click()
            await g2.wait_for_timeout(250)
            marked2 = await g2.evaluate("""() => [...document.querySelectorAll('#bookin [data-day], #bookin .jday, #bookin .cal-day')].filter(c => c.querySelector('svg')).length""")
            check('eBird past day appears on the calendar (1 marked day)', marked2 == 1, f'marked2={marked2}')
        await ctx2.close()

        # 3. Empty save shows a friendly empty state with no errors
        ctx3, g3 = await new_page({'region': 'nz', 'sightings': []})
        await g3.locator('#bookb').click()
        await g3.wait_for_timeout(250)
        jtab3 = g3.locator('#bookin button, #bookin [role="tab"]').filter(has_text=re.compile(r'journal', re.I))
        if await jtab3.count() > 0:
            await jtab3.first.click()
            await g3.wait_for_timeout(250)
            empty_txt = (await g3.locator('#bookin').inner_text()).strip().lower()
            check('Empty save shows friendly empty state',
                  ('no ' in empty_txt or 'yet' in empty_txt or '0 birding days' in empty_txt or 'first' in empty_txt), empty_txt[:400])
        await ctx3.close()

        check('no page errors', not errs, str(errs))
        await b.close()
    print(f'{len(passed)} passed, {len(failed)} failed')
    sys.exit(1 if failed else 0)

asyncio.run(main())
