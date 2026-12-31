"""Acceptance: Today's bird to look for (daily spotting challenge, flat +30 bonus).
Run: /workspace/birdn-feedback/venv/bin/python3 tests/todays_bird.py"""
import pathlib, asyncio, sys, json, re
from playwright.async_api import async_playwright

U = (pathlib.Path(__file__).resolve().parent.parent / 'index.html').as_uri()
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))

def fake_date_script(iso_str):
    return f"""(() => {{
      const Fixed = new Date({json.dumps(iso_str)}).getTime();
      const RealDate = Date;
      class FakeDate extends RealDate {{
        constructor(...a) {{ super(...(a.length ? a : [Fixed])); }}
        static now() {{ return Fixed; }}
      }}
      window.Date = FakeDate;
    }})();"""

async def get_chip_info(g):
    return await g.evaluate("""() => {
      const saw = document.getElementById('saw');
      const sawRect = saw ? saw.getBoundingClientRect() : null;
      const chip = document.getElementById('today') || document.querySelector('[data-today-bird], .today-chip, #challenge');
      if (!chip) return null;
      const st = getComputedStyle(chip);
      if (chip.hidden || st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) === 0) return null;
      const r = chip.getBoundingClientRect();
      return {
        text: chip.innerText.trim(),
        birdId: chip.dataset.birdId || chip.dataset.b || '',
        done: chip.classList.contains('done') || chip.dataset.done === '1' || /[✓✔]/.test(chip.innerText),
        hasSvg: !!chip.querySelector('svg'),
        aboveSaw: sawRect ? (r.bottom <= sawRect.top + 8) : false,
      };
    }""")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        errs = []

        async def new_page(iso='2026-12-30T12:00:00', seed_welcome=True):
            ctx = await b.new_context(viewport={'width': 390, 'height': 780})
            if iso:
                await ctx.add_init_script(fake_date_script(iso))
            g = await ctx.new_page()
            g.on('pageerror', lambda e: errs.append(str(e)))
            await g.goto(U, wait_until='domcontentloaded')
            if seed_welcome:
                await g.evaluate("() => localStorage.setItem('birdr.welcome', '1')")
                await g.reload(wait_until='domcontentloaded')
            await g.wait_for_timeout(500)
            return ctx, g

        # 1. Fresh NZ session shows chip above "I saw a bird"
        ctx, g = await new_page('2026-12-30T12:00:00', seed_welcome=True)
        chip1 = await get_chip_info(g)
        check('NZ session: today chip is visible above "I saw a bird"', bool(chip1 and chip1['aboveSaw']), str(chip1))
        check('NZ session: chip has portrait SVG and mentions +30', bool(chip1 and chip1['hasSvg'] and '+30' in chip1['text']), str(chip1))

        # 2. Reloading the same day shows the same bird
        await g.reload(wait_until='domcontentloaded')
        await g.wait_for_timeout(400)
        chip2 = await get_chip_info(g)
        check('same day reload: shows the exact same bird', bool(chip1 and chip2 and chip1['text'] == chip2['text']), f"{chip1} vs {chip2}")

        # 3. Logging today's bird gives normal value + 30 and special toast; second log gives no second bonus
        if chip1:
            # Find which bird is today's bird by matching active NZ bird names in chip text
            bird_info = await g.evaluate("""(chipText) => {
              const txt = chipText.toLowerCase();
              // Find bird via data attribute or matching against known text
              const chip = document.getElementById('today') || document.querySelector('[data-today-bird], .today-chip, #challenge');
              return { id: chip?.dataset.birdId || chip?.dataset.b || '', text: chipText };
            }""", chip1['text'])

            # Extract bird name from chip text (e.g. "Today's bird: look for a Tūī · +30 bonus")
            m = re.search(r'look for (?:an? )?(.+?)(?:s*[·•|]|s*+30|$)', chip1['text'], re.I)
            query_name = m.group(1).strip() if m else ''
            if not query_name and bird_info['id']:
                query_name = bird_info['id']

            await g.locator('#saw').click()
            await g.wait_for_timeout(200)
            await g.locator('#birdSearch').fill(query_name)
            await g.wait_for_timeout(250)
            # Click matching bird's "That's it" button
            btns = g.locator('#stepbody .match button[data-b]')
            cnt = await btns.count()
            target_btn = btns.first
            if bird_info['id']:
                exact = g.locator(f"#stepbody .match button[data-b='{bird_info['id']}']")
                if await exact.count():
                    target_btn = exact.first
            check('today bird is findable in search', cnt > 0, f'query={query_name!r}, count={cnt}')
            if cnt > 0:
                await target_btn.click()
                await g.wait_for_timeout(400)
                toast_txt = (await g.locator('#toast').inner_text()).strip()
                store1 = json.loads(await g.evaluate("() => localStorage.getItem('birdr.v1') || '{}'"))
                sightings1 = store1.get('sightings', [])
                seeds_txt1 = (await g.locator('#seeds').text_content() or '').strip()
                seeds_num1 = int(re.search(r'\d+', seeds_txt1).group()) if re.search(r'\d+', seeds_txt1) else 0
                first_v = sightings1[0]['v'] if sightings1 else 0
                # Normal first-sighting value for any bird is >= 20, so with +30 it must be >= 50
                check('logging today bird: special toast mentions today\'s bird and +30',
                      'today' in toast_txt.lower() and '+30' in toast_txt, toast_txt)
                check('logging today bird: awards normal value + 30',
                      first_v >= 50 and seeds_num1 >= 50, f'v={first_v}, seeds={seeds_num1}')
                check('logging today bird: stores challengeDone dayKey in birdr.v1',
                      store1.get('challengeDone') == 20261230, f"challengeDone={store1.get('challengeDone')}")
                chip_done = await get_chip_info(g)
                check('logging today bird: chip shows done/tick state',
                      bool(chip_done and chip_done['done']), str(chip_done))

                await g.screenshot(path='/workspace/birdn-pr-screenshots/todays-bird-done.png')

                # Log the same bird again today -> should only add +2, no second +30
                await g.locator('#saw').click()
                await g.wait_for_timeout(200)
                await g.locator('#birdSearch').fill(query_name)
                await g.wait_for_timeout(250)
                if bird_info['id'] and await g.locator(f"#stepbody .match button[data-b='{bird_info['id']}']").count():
                    await g.locator(f"#stepbody .match button[data-b='{bird_info['id']}']").first.click()
                else:
                    await g.locator('#stepbody .match button[data-b]').first.click()
                await g.wait_for_timeout(400)
                store2 = json.loads(await g.evaluate("() => localStorage.getItem('birdr.v1') || '{}'"))
                sightings2 = store2.get('sightings', [])
                second_v = sightings2[-1]['v'] if len(sightings2) >= 2 else -1
                seeds_txt2 = (await g.locator('#seeds').text_content() or '').strip()
                seeds_num2 = int(re.search(r'\d+', seeds_txt2).group()) if re.search(r'\d+', seeds_txt2) else 0
                check('second log same day: no second +30 bonus (only +2)',
                      second_v == 2 and seeds_num2 == seeds_num1 + 2, f'second_v={second_v}, seeds1={seeds_num1}, seeds2={seeds_num2}')
        await ctx.close()

        # 4. Different dates produce different birds (test 6 consecutive days)
        day_birds = []
        for d in range(1, 7):
            ctx_d, g_d = await new_page(f'2026-12-{20+d:02d}T12:00:00', seed_welcome=True)
            ci = await get_chip_info(g_d)
            if d == 1:
                await g_d.screenshot(path='/workspace/birdn-pr-screenshots/todays-bird.png')
            day_birds.append(ci['text'] if ci else None)
            await ctx_d.close()
        unique_days = len(set(x for x in day_birds if x))
        check('faking +1 day across 6 days produces different birds (>=3 distinct)', unique_days >= 3, str(day_birds))

        # 5. Switching to US West changes the chip to a US West bird
        ctx_r, g_r = await new_page('2026-12-30T12:00:00', seed_welcome=True)
        nz_chip = await get_chip_info(g_r)
        await g_r.locator('#bookb').click()
        await g_r.wait_for_timeout(200)
        await g_r.locator('#bookCountrySelect').select_option('us')
        await g_r.wait_for_timeout(150)
        await g_r.locator('#bookUsRegionSelect').select_option('us-west')
        await g_r.wait_for_timeout(200)
        await g_r.locator('#shutbook').click()
        await g_r.wait_for_timeout(200)
        us_chip = await get_chip_info(g_r)
        check('switching to US West changes chip to a US West bird',
              bool(nz_chip and us_chip and nz_chip['text'] != us_chip['text']), f'nz={nz_chip} vs us={us_chip}')
        # Verify the US West chip bird is actually in US West search
        if us_chip:
            m_us = re.search(r'look for (?:an? )?(.+?)(?:s*[·•|]|s*+30|$)', us_chip['text'], re.I)
            q_us = m_us.group(1).strip() if m_us else ''
            await g_r.locator('#saw').click()
            await g_r.wait_for_timeout(200)
            await g_r.locator('#birdSearch').fill(q_us)
            await g_r.wait_for_timeout(200)
            us_cnt = await g_r.locator('#stepbody .match button[data-b]').count()
            check('US West chip bird exists in US West active birds', us_cnt > 0, f'q_us={q_us!r}, cnt={us_cnt}')
        await ctx_r.close()

        check('no page errors', not errs, str(errs))
        await b.close()
    print(f'{len(passed)} passed, {len(failed)} failed')
    sys.exit(1 if failed else 0)

asyncio.run(main())
