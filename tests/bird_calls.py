"""Acceptance: Listen button with real bird calls on match cards, bird card, and garden birds.
Run: /workspace/birdn-feedback/venv/bin/python3 tests/bird_calls.py"""
import pathlib, asyncio, sys, json, re
from playwright.async_api import async_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
U = (ROOT / 'index.html').as_uri()
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f'  [{detail}]' if detail and not ok else ''))

async def audio_state(g):
    return await g.evaluate("""() => {
      const els = [...document.querySelectorAll('audio')];
      const active = els.find(a => !a.paused) || els[0] || null;
      return {
        count: els.length,
        anyPlaying: els.some(a => !a.paused && !a.ended),
        src: active ? (active.currentSrc || active.getAttribute('src') || active.src || '') : '',
        paused: active ? active.paused : true,
      };
    }""")

async def main():
    # Verify audio assets & credits exist and are small
    credits_file = ROOT / 'audio' / 'CREDITS.md'
    mp3s = sorted((ROOT / 'audio').glob('*.mp3'))
    check('audio/CREDITS.md exists and >= 15 mp3 clips bundled (<= 100KB each)',
          credits_file.exists() and len(mp3s) >= 15 and all(p.stat().st_size <= 102400 for p in mp3s),
          f'credits={credits_file.exists()}, clips={len(mp3s)}')

    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome', args=['--autoplay-policy=no-user-gesture-required'])
        errs = []
        ctx = await b.new_context(viewport={'width': 390, 'height': 780})
        g = await ctx.new_page()
        g.on('pageerror', lambda e: errs.append(str(e)))
        g.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)

        await g.goto(U, wait_until='domcontentloaded')
        await g.evaluate("() => localStorage.setItem('birdr.welcome', '1')")
        await g.reload(wait_until='domcontentloaded')
        await g.wait_for_timeout(500)

        # 1. No audio plays on page load
        st0 = await audio_state(g)
        check('no audio plays on load before any tap', not st0['anyPlaying'], str(st0))

        # 2. Search "tui" -> Listen button on match card plays Tūī clip and shows credit
        await g.locator('#saw').click()
        await g.wait_for_timeout(200)
        await g.locator('#birdSearch').fill('tui')
        await g.wait_for_timeout(250)
        tui_listen = g.locator('#stepbody .match button').filter(has_text=re.compile(r'listen|stop|pause', re.I))
        check('Tūī match card has a Listen button', await tui_listen.count() > 0)
        if await tui_listen.count() > 0:
            await tui_listen.first.click()
            await g.wait_for_timeout(450)
            st1 = await audio_state(g)
            step_txt = (await g.locator('#stepbody').inner_text()).strip()
            check('tapping Listen on Tūī plays audio with tui clip src',
                  st1['anyPlaying'] and 'tui' in st1['src'].lower(), str(st1))
            check('credit line is visible when Tūī clip plays',
                  'tom ackroyd' in step_txt.lower() and 'cc by' in step_txt.lower(), step_txt[:500])
            await g.screenshot(path='/workspace/birdn-pr-screenshots/bird-calls-match.png')
            # Stop playback before next step
            await tui_listen.first.click()
            await g.wait_for_timeout(200)

        # 3. Bird with no clip (Kererū) has NO Listen button
        await g.locator('#birdSearch').fill('kereru')
        await g.wait_for_timeout(250)
        kereru_listen = g.locator('#stepbody .match button').filter(has_text=re.compile(r'listen', re.I))
        check('bird with no clip (Kererū) shows no Listen button', await kereru_listen.count() == 0)

        # 4. Log Tūī so it visits the garden and appears in Book
        await g.locator('#birdSearch').fill('tui')
        await g.wait_for_timeout(200)
        await g.locator("#stepbody .match button[data-b='tui']").first.click()
        await g.wait_for_timeout(600)

        # 5. Open Tūī bird card from Book -> Listen button works and shows credit
        await g.locator('#bookb').click()
        await g.wait_for_timeout(250)
        await g.locator("#bookin button[data-c='tui']").first.click()
        await g.wait_for_timeout(250)
        card_listen = g.locator('#cardin button').filter(has_text=re.compile(r'listen|stop|pause', re.I))
        check('Tūī bird card has a Listen button', await card_listen.count() > 0)
        if await card_listen.count() > 0:
            await card_listen.first.click()
            await g.wait_for_timeout(450)
            st2 = await audio_state(g)
            card_txt = (await g.locator('#cardin').inner_text()).strip()
            check('tapping Listen on bird card plays Tūī clip and shows credit',
                  st2['anyPlaying'] and 'tui' in st2['src'].lower() and 'tom ackroyd' in card_txt.lower(), f'{st2} | {card_txt[:300]}')
            await g.screenshot(path='/workspace/birdn-pr-screenshots/bird-calls-card.png')
            await card_listen.first.click()
            await g.wait_for_timeout(200)
        await g.locator('#shut').click()
        await g.wait_for_timeout(150)
        await g.locator('#shutbook').click()
        await g.wait_for_timeout(300)

        # 6. Garden sound toggle: OFF by default -> tapping garden Tūī plays nothing; ON -> plays Tūī clip
        sound_btn = g.locator('#sound, #soundb, button[aria-label*="sound" i], button[aria-label*="mute" i]')
        check('sound toggle button exists', await sound_btn.count() > 0)
        if await sound_btn.count() > 0:
            pressed = await sound_btn.first.get_attribute('aria-pressed')
            check('sound toggle is off by default', pressed == 'false', f'aria-pressed={pressed}')

            # Wait for garden Tūī to exist and click it while sound is OFF
            garden_tui = g.locator("#birds .bird[aria-label*='Tūī' i], #birds .bird[aria-label*='Tui' i]").first
            if await garden_tui.count() > 0:
                await garden_tui.dispatch_event('click')
                await g.wait_for_timeout(350)
                st_off = await audio_state(g)
                check('with sound toggle OFF, tapping garden Tūī plays no audio', not st_off['anyPlaying'], str(st_off))
                check('card opened by tapping a garden bird is modal',
                      await g.evaluate("() => document.getElementById('card').matches(':modal')"))
                await g.locator('#shut').click()
                await g.wait_for_timeout(200)

                # Turn sound toggle ON
                await sound_btn.first.click()
                await g.wait_for_timeout(200)
                pressed_on = await sound_btn.first.get_attribute('aria-pressed')
                check('sound toggle turns ON and saves to birdr.v1',
                      pressed_on == 'true' and json.loads(await g.evaluate("() => localStorage.getItem('birdr.v1') || '{}'")).get('sound') is True)

                await garden_tui.dispatch_event('click')
                await g.wait_for_timeout(450)
                st_on = await audio_state(g)
                check('with sound toggle ON, tapping garden Tūī plays its clip',
                      st_on['anyPlaying'] and 'tui' in st_on['src'].lower(), str(st_on))
                hello_txt = (await g.locator('#cardin').inner_text()).lower()
                check('garden hello shows the credit line while the clip plays',
                      'tom ackroyd' in hello_txt and 'cc by' in hello_txt, hello_txt[:300])

        check('no console or page errors', not errs, str(errs))
        await ctx.close()
        await b.close()
    print(f'{len(passed)} passed, {len(failed)} failed')
    sys.exit(1 if failed else 0)

asyncio.run(main())
