import pathlib, asyncio
from urllib.parse import parse_qs
from playwright.async_api import async_playwright

U = (pathlib.Path(__file__).resolve().parent.parent / 'index.html').as_uri()
FIELDS = ('type', 'description', 'steps', 'name', 'email')
PRIMARY = ('#saw', '#bookb', '#shopb', '#seeds', '#time', '#goL', '#goR')
TEXT = 'The tui never lands on the feeder'
EMAIL = 'tester@example.com'
passed, failed = [], []

def check(name, ok, detail=''):
    (passed if ok else failed).append(name)
    print(('PASS ' if ok else 'FAIL ') + name + (f' ({detail})' if detail and not ok else ''))

def overlap(a, b):
    return a and b and a['x'] < b['x'] + b['width'] and b['x'] < a['x'] + a['width'] and a['y'] < b['y'] + b['height'] and b['y'] < a['y'] + a['height']

async def dialog_open(g):
    return await g.evaluate("""() => [...document.querySelectorAll('[role=dialog],dialog')].some(d =>
        (d.tagName === 'DIALOG' ? d.open : !d.hidden && d.getClientRects().length > 0) && /feedback/i.test(d.textContent))""")

async def modal(g):
    return g.locator('[role=dialog][aria-modal=true]').filter(has_text='Feedback').first

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(channel='chrome')
        errs = []

        async def page(w, h, status=200):
            g = await (await b.new_context(viewport={'width': w, 'height': h})).new_page()
            g.on('pageerror', lambda e: errs.append(str(e)))
            posts = []
            async def handle(route):
                if route.request.method == 'POST':
                    posts.append(route.request)
                    await route.fulfill(status=status, body='ok' if status == 200 else 'no')
                else:
                    await route.continue_()
            await g.route(lambda url: url in ('file:///', 'file://') or (url.startswith('http') and url.rstrip('/').count('/') == 2), handle)
            await g.goto(U, wait_until='domcontentloaded')
            await g.wait_for_timeout(400)
            return g, posts

        # 1. hidden static form for Netlify Forms detection
        g, _ = await page(390, 844)
        hidden = await g.evaluate("""() => { const f = document.querySelector('form[name=feedback][data-netlify=true][hidden]');
            return f ? [...f.elements].map(e => e.name) : null }""")
        check('hidden static form name=feedback data-netlify', hidden is not None)
        check('hidden form has all 5 fields', hidden is not None and all(f in hidden for f in FIELDS), str(hidden))

        # 2. button visible and clickable, no overlap, on phone and desktop
        for w, h in ((390, 844), (1280, 800)):
            g, _ = await page(w, h)
            btn = g.locator('#btnFeedback')
            vis = await btn.count() > 0 and await btn.is_visible()
            check(f'{w}x{h} Feedback button visible', vis)
            if vis:
                box = await btn.bounding_box()
                inside = box['x'] >= 0 and box['y'] >= 0 and box['x'] + box['width'] <= w and box['y'] + box['height'] <= h
                check(f'{w}x{h} button inside viewport', inside, str(box))
                hits = []
                for sel in PRIMARY:
                    o = g.locator(sel)
                    if await o.count() and await o.is_visible() and overlap(box, await o.bounding_box()):
                        hits.append(sel)
                check(f'{w}x{h} button does not overlap main controls', not hits, str(hits))
                name = (await btn.inner_text()).strip() or await btn.get_attribute('aria-label') or ''
                check(f'{w}x{h} button has accessible name Feedback', 'feedback' in name.lower(), name)
                try:
                    await btn.click(timeout=3000)
                    await g.wait_for_timeout(300)
                    check(f'{w}x{h} click opens feedback dialog', await dialog_open(g))
                except Exception as e:
                    check(f'{w}x{h} click opens feedback dialog', False, str(e)[:120])

        # 3. modal fields, Close and Escape
        g, _ = await page(390, 844)
        try:
            await g.click('#btnFeedback', timeout=3000)
            await g.wait_for_timeout(300)
        except Exception:
            pass
        m = await modal(g)
        opened = await m.count() > 0 and await m.is_visible()
        check('modal has role=dialog aria-modal=true', opened)
        if opened:
            form = m.locator('form[name=feedback]')
            check('modal form name=feedback data-netlify', await form.count() > 0 and await form.get_attribute('data-netlify') == 'true')
            check('modal hidden form-name=feedback', await m.locator('input[type=hidden][name=form-name][value=feedback]').count() == 1)
            check('type is a select with Bug and Feature idea', await m.locator('select[name=type]').count() == 1 and
                  sorted(await m.locator('select[name=type] option').all_inner_texts()) == sorted(['Bug', 'Feature idea']))
            check('description textarea required', await m.locator('textarea[name=description][required]').count() == 1)
            check('steps textarea optional', await m.locator('textarea[name=steps]:not([required])').count() == 1)
            check('name input optional', await m.locator('input[name=name]:not([required])').count() == 1)
            check('email input type=email optional', await m.locator('input[name=email][type=email]:not([required])').count() == 1)
            labels = {}
            for f in FIELDS:
                labels[f] = await m.locator(f'[name={f}]').evaluate("""e => {
                    const l = e.labels && e.labels[0]; return (l ? l.textContent : e.getAttribute('aria-label') || '').trim() }""") if await m.locator(f'[name={f}]').count() else ''
            check('every field has a label', all(labels.values()), str(labels))
            el = labels['email'].lower()
            check('email label says optional and that we will email them', 'optional' in el and 'email you' in el, labels['email'])
            close = m.get_by_role('button', name='Close')
            check('modal has Close and Send buttons', await close.count() >= 1 and await m.locator('button[type=submit]').count() == 1)
            if await close.count():
                await close.first.click()
                await g.wait_for_timeout(300)
                check('Close dismisses the modal', not await dialog_open(g))
                await g.click('#btnFeedback')
                await g.wait_for_timeout(300)
                await g.keyboard.press('Escape')
                await g.wait_for_timeout(300)
                check('Escape dismisses the modal', not await dialog_open(g))
                check('garden still usable after closing', await g.locator('#saw').is_visible())
        else:
            for n in ('modal form fields', 'Close and Escape dismiss the modal'):
                check(n, False, 'modal did not open')

        async def fill_and_send(g):
            await g.click('#btnFeedback', timeout=3000)
            await g.wait_for_timeout(300)
            m = await modal(g)
            await m.locator('select[name=type]').select_option(label='Feature idea')
            await m.locator('textarea[name=description]').fill(TEXT)
            await m.locator('textarea[name=steps]').fill('Open the shop')
            await m.locator('input[name=name]').fill('Sam')
            await m.locator('input[name=email]').fill(EMAIL)
            await m.locator('button[type=submit]').click()
            await g.wait_for_timeout(600)
            return m

        # 4. successful send
        g, posts = await page(390, 844, 200)
        try:
            m = await fill_and_send(g)
            check('send posts once to /', len(posts) == 1, str(len(posts)))
            if posts:
                r = posts[0]
                body = parse_qs(r.post_data or '')
                check('post is urlencoded', (r.headers.get('content-type') or '').startswith('application/x-www-form-urlencoded'), r.headers.get('content-type'))
                want = {'form-name': 'feedback', 'type': 'Feature idea', 'description': TEXT, 'steps': 'Open the shop', 'name': 'Sam', 'email': EMAIL}
                check('post body has form-name and entered values', all(body.get(k) == [v] for k, v in want.items()), str(body))
            txt = await m.inner_text() if await m.count() else ''
            check('shows Thank you! Your feedback was sent.', 'Thank you!' in txt and 'Your feedback was sent.' in txt, txt[:120])
            done = m.get_by_role('button', name='Close')
            check('confirmation has a Close button', await done.count() >= 1)
            if await done.count():
                await done.first.click()
                await g.wait_for_timeout(300)
                check('confirmation Close dismisses the modal', not await dialog_open(g))
        except Exception as e:
            check('successful send flow', False, str(e)[:160])

        # 5. failed send keeps the input
        g, posts = await page(390, 844, 500)
        try:
            m = await fill_and_send(g)
            check('failed send attempted the post', len(posts) == 1, str(len(posts)))
            txt = await m.inner_text() if await m.count() else ''
            check('shows friendly error', 'Sorry, that did not send. Please try again in a moment.' in txt, txt[:160])
            check('modal stays open after error', await dialog_open(g))
            kept = await m.locator('textarea[name=description]').input_value() if await m.locator('textarea[name=description]').count() else None
            kept_email = await m.locator('input[name=email]').input_value() if await m.locator('input[name=email]').count() else None
            check('keeps the typed text and email', kept == TEXT and kept_email == EMAIL, f'{kept!r} {kept_email!r}')
        except Exception as e:
            check('failed send flow', False, str(e)[:160])

        check('no page errors', not errs, str(errs))
        await b.close()
    print(f'{len(passed)} passed, {len(failed)} failed')
    raise SystemExit(1 if failed else 0)

asyncio.run(main())
