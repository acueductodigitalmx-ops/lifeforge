"""Lifeforge V3 browser tests. Serves the PWA on localhost and routes Scryfall traffic to mock_scryfall.Mock.
Run: python3 run_tests.py  (needs playwright + chromium)"""
import asyncio, subprocess, sys, os, time, json
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.dirname(__file__))
from mock_scryfall import Mock

APP = os.path.join(os.path.dirname(__file__), '..')
PORT = 8765
URL = f'http://localhost:{PORT}/'
OUT = os.path.join(os.path.dirname(__file__), 'shots')
os.makedirs(OUT, exist_ok=True)
results = []

def check(name, ok, detail=''):
    results.append((name, bool(ok), detail))
    print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''), flush=True)

async def lives(pg):
    return await pg.eval_on_selector_all('.p .num b', 'e=>e.map(x=>x.textContent)')

async def open_seat(pg, i):
    if await pg.is_visible('#sheet'):
        await pg.keyboard.press('Escape')
    await pg.click(f'.p[data-i="{i}"] .name', force=True)
    await pg.wait_for_selector(f'details[data-pe="{i}"][open]')

async def pick(pg, seat, slot, query, result_idx=0, print_idx=None, mock=None):
    await pg.click(f'[data-find="{seat}:{slot}"]')
    await pg.fill('#q', query)
    await pg.wait_for_function("q => { const r=document.querySelector('#res'); return r && r.innerText.toLowerCase().includes(q) }", arg=query[:4].lower(), timeout=5000)
    await pg.click(f'[data-res="{result_idx}"]')
    await pg.wait_for_selector('#prn .pt', timeout=5000)
    await pg.wait_for_timeout(300)
    await pg.click(f'[data-print="{print_idx if print_idx is not None else 0}"]')
    await pg.wait_for_selector(f'details[data-pe="{seat}"][open]')

async def main():
    from PIL import Image as _I
    _I.new('RGB', (900, 600), (40, 120, 200)).save('/tmp/upload.jpg')
    srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(PORT), '--directory', APP], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.8)
    mock = Mock()
    errors = []
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch()
            ctx = await b.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, device_scale_factor=2)
            await ctx.route('**/*', mock.handle)
            pg = await ctx.new_page()
            pg.on('pageerror', lambda e: errors.append(str(e)))
            pg.on('requestfailed', lambda r: mock.aborted.append(r.url) if 'api.scryfall.com' in r.url else None)
            await pg.goto(URL)
            await pg.evaluate('navigator.serviceWorker.ready')
            await pg.reload()
            sw = await pg.evaluate('!!navigator.serviceWorker.controller')
            check('Service worker installs and controls the page', sw)
            check('First run shows a hint for the centre orb', await pg.is_visible('#hint'))

            # ---- commander search: debounce ----
            await open_seat(pg, 0)
            await pg.click('[data-find="0:0"]')
            mock.api_log.clear()
            for k in range(1, 5):
                await pg.fill('#q', 'atra'[:k]); await pg.wait_for_timeout(60)
            await pg.wait_for_selector('#res .rs', timeout=5000)
            searches = [u for u, _ in mock.api_log if 'cards/search' in u]
            check('Search is debounced (4 keystrokes → 1 request)', len(searches) == 1, f'{len(searches)} request(s)')
            check('Search filters to commander-eligible cards', 'is%3Acommander' in searches[0] or 'is:commander' in searches[0], searches[0][:120])
            check('Requests send an Accept header', all(a for _, a in mock.api_log), mock.api_log[0][1])
            txt = await pg.inner_text('#res')
            check('Results show name, type and colour identity', "Atraxa, Praetors' Voice" in txt and 'Legendary Creature' in txt and await pg.locator('#res .pip').count() == 4)
            await pg.screenshot(path=f'{OUT}/search.png')

            # ---- stale request cancelled ----
            mock.delay = {'kra': 1.2}
            mock.aborted.clear()
            await pg.fill('#q', 'kra'); await pg.wait_for_timeout(700)
            mock.delay = {}
            await pg.fill('#q', 'tymna'); await pg.wait_for_timeout(1500)
            txt = await pg.inner_text('#res')
            check('Stale search is cancelled and only the latest results show', any('kra' in u for u in mock.aborted) and 'Tymna' in txt and 'Kraum' not in txt, f'aborted={len(mock.aborted)}')

            # ---- printings + artwork selection ----
            await pg.fill('#q', 'atraxa'); await pg.wait_for_function("document.querySelector('#res') && document.querySelector('#res').innerText.includes('Atraxa')")
            await pg.click('[data-res="0"]'); await pg.wait_for_selector('#prn .pt:nth-child(3)', timeout=5000)
            n_prints = await pg.locator('#prn .pt').count()
            check('Alternate printings load (3 artworks)', n_prints == 3, str(n_prints))
            flags = await pg.locator('#prn .flag').count()
            check('Special-frame printing is flagged in the picker', flags == 1, f'{flags} flagged')
            await pg.screenshot(path=f'{OUT}/prints.png')
            await pg.click('[data-print="1"]'); await pg.wait_for_selector('details[data-pe="0"][open]')
            st = await pg.evaluate('__lf.S.players[0]')
            check('Chosen printing is stored with its ID', st['cmds'][0]['id'] == 'a2', st['cmds'][0]['id'])
            check('Accent suggested from colour identity (W → Dawn)', st['c'] == 4, str(st['c']))
            await pg.wait_for_timeout(600)
            art = await pg.evaluate('''(()=>{const im=document.querySelector('.p[data-i="0"] .art img');return im?{w:im.naturalWidth,src:im.src.slice(0,5),card:im.classList.contains('card')}:null})()''')
            check('Tall panel (auto) shows the whole card, uncropped', art and art['w'] == 488 and art['card'] and await pg.evaluate("s=>getComputedStyle(document.querySelector(s)).objectFit", '.p[data-i="0"] .art img') == 'contain', json.dumps(art))
            await pg.click('[data-amode="0"] button[data-v="art"]'); await pg.wait_for_timeout(600)
            art = await pg.evaluate('''(()=>{const im=document.querySelector('.p[data-i="0"] .art img');return im?{w:im.naturalWidth,src:im.src.slice(0,5)}:null})()''')
            check('"Art only" shows the art_crop on the battlefield panel', art and art['w'] == 626, json.dumps(art))
            await pg.wait_for_timeout(400)
            idb = await pg.evaluate('''new Promise(r=>{const q=indexedDB.open('lifeforge');q.onsuccess=()=>{const c=q.result.transaction('img').objectStore('img').count();c.onsuccess=()=>r(c.result)}})''')
            check('Selected artwork cached locally in IndexedDB (as a blob)', art['src'] == 'blob:' and idb >= 1, f"{idb} cached, img src {art['src']}")
            used = [u for u in mock.img_log if '/art_crop/' in u and 'a2' in u]
            check('Panel uses the art_crop image', bool(used))
            cr = await pg.inner_text('.p[data-i="0"] .cr')
            check('Artist credit for the chosen printing on the panel', 'Artist Two' in cr, cr)
            await pg.click('[data-card="0:0"]'); await pg.wait_for_selector('.cv img')
            cv = await pg.inner_text('.cv')
            nimg = await pg.evaluate("document.querySelector('.cv img').src")
            check('Card view shows normal image, artist, legal line and Scryfall link', '/normal/' in nimg and 'Artist Two' in cv and 'Wizards of the Coast' in cv and await pg.locator('.cv a[href^="https://scryfall.com/"]').count() == 1)
            await pg.screenshot(path=f'{OUT}/cardview.png')
            await pg.click('.cv ~ * [data-view], .ph [data-view="game"]')

            # framing
            await pg.wait_for_selector('details[data-pe="0"][open]')
            await pg.evaluate('''(()=>{const r=document.querySelector('[data-av="0:y"]');r.value=80;r.dispatchEvent(new Event('input',{bubbles:true}));const z=document.querySelector('[data-av="0:z"]');z.value=1.5;z.dispatchEvent(new Event('input',{bubbles:true}))})()''')
            sty = await pg.evaluate('''(()=>{const im=document.querySelector('.p[data-i="0"] .art img');return [im.style.objectPosition,im.style.transform]})()''')
            check('Art position and zoom adjust without altering the image', sty[0] == '50% 80%' and 'scale(1.5)' in sty[1], str(sty))
            filt = await pg.evaluate('''getComputedStyle(document.querySelector('.p[data-i="0"] .art img')).filter''')
            check('No filter applied to the artwork', filt == 'none', filt)

            # ---- partners ----
            await pg.click('#x') if await pg.locator('#x').count() else None
            await open_seat(pg, 1)
            await pick(pg, 1, 0, 'kraum')
            await pg.click('[data-partner="1"]')
            await pg.click('[data-find="1:1"]'); await pg.fill('#q', 'tym'); await pg.wait_for_function("document.querySelector('#res').innerText.includes('Tymna')")
            q_partner = [u for u, _ in mock.api_log if 'cards/search' in u][-1]
            check('Partner slot searches partner-eligible cards', 'keyword%3Apartner' in q_partner, q_partner[:140])
            await pg.click('[data-res="0"]'); await pg.wait_for_selector('#prn .pt'); await pg.click('[data-print="0"]')
            await pg.wait_for_timeout(700)
            n_img = await pg.locator('.p[data-i="1"] .art img').count()
            cr1 = await pg.inner_text('.p[data-i="1"] .cr')
            check('Partner commanders show as split art with both artists credited', n_img == 2 and 'Artist Four' in cr1 and 'Artist Five' in cr1, f'{n_img} imgs, {cr1}')

            # ---- background ----
            await open_seat(pg, 2)
            await pick(pg, 2, 0, 'wilson')
            await pg.click('[data-partner="2"]')
            await pg.click('[data-find="2:1"]'); await pg.fill('#q', 'giants'); await pg.wait_for_function("document.querySelector('#res').innerText.includes('Giants')")
            q_bg = [u for u, _ in mock.api_log if 'cards/search' in u][-1]
            check('"Choose a Background" commander searches Backgrounds', 't%3Abackground' in q_bg, q_bg[:140])
            await pg.click('[data-res="0"]'); await pg.wait_for_selector('#prn .pt'); await pg.click('[data-print="0"]')
            names = await pg.evaluate('__lf.S.players[2].cmds.map(c=>c.name)')
            check('Background paired with its commander', names == ['Wilson, Refined Grizzly', 'Raised by Giants'], str(names))

            # ---- double-faced ----
            await open_seat(pg, 3)
            await pick(pg, 3, 0, 'esika')
            await pg.wait_for_timeout(500)
            src_front = await pg.evaluate('__lf.S.players[3].cmds[0].faces[0].art')
            cr3 = await pg.inner_text('.p[data-i="3"] .cr')
            await pg.click('[data-face="3:0"]'); await pg.wait_for_timeout(600)
            cr3b = await pg.inner_text('.p[data-i="3"] .cr')
            f = await pg.evaluate('__lf.S.players[3].cmds[0].face')
            check('Double-faced card: each face has its own art and artist credit', f == 1 and 'Artist Eight' in cr3 and 'Artist Nine' in cr3b and '/art_crop/' in src_front, f'{cr3} → {cr3b}')
            await pg.click('[data-card="3:0"]'); await pg.wait_for_selector('.cv img')
            check('Card view shows both faces', await pg.locator('.cv img').count() == 2)
            await pg.click('.ph [data-view="game"]')

            # ---- saved decks + per-deck shortcuts ----
            await open_seat(pg, 0)
            await pg.fill('[data-deck="0"]', 'Superfriends')
            await pg.click('[data-savedeck="0"]')
            d = await pg.evaluate('__lf.D')
            check('Save deck stores commander, printing, art framing, name, colour', len(d) == 1 and d[0]['cmds'][0]['id'] == 'a2' and d[0]['view']['y'] == 80 and d[0]['player'] == 'Player 1' and d[0]['c'] == 4 and d[0]['name'] == 'Superfriends')
            await pg.click('[data-view="act"]'); await pg.click('[data-k=src] button[data-v="0"]')
            await pg.click('[data-type="drain"]'); await pg.fill('#scn', 'Deck drain'); await pg.click('#scsave')
            d = await pg.evaluate('__lf.D[0].shortcuts.map(s=>s.name)')
            g = await pg.evaluate('JSON.parse(localStorage.getItem("lifeforge-shortcuts")).map(s=>s.name)')
            check('Shortcut saved to the seat\'s deck, not globally', d == ['Deck drain'] and 'Deck drain' not in g)
            await pg.click('[data-k=src] button[data-v="2"]')
            check('Other seats do not see that deck\'s shortcuts', 'Deck drain' not in await pg.inner_text('.scs'))
            await pg.click('[data-view="game"]')
            await pg.click(f'[data-ddup="{(await pg.evaluate("__lf.D[0].id"))}"]')
            check('Duplicate deck', await pg.evaluate('__lf.D.length') == 2 and await pg.evaluate('__lf.D[1].name') == 'Superfriends copy')
            copy_id = await pg.evaluate('__lf.D[1].id')
            await pg.click(f'[data-ddel="{copy_id}"]'); await pg.click(f'[data-ddel="{copy_id}"]')
            check('Delete deck (two-tap confirm)', await pg.evaluate('__lf.D.length') == 1)
            await pg.locator('[data-drn]').first.fill('Superfriends v2')
            check('Rename deck updates linked seat', await pg.evaluate('__lf.S.players[0].deck') == 'Superfriends v2')

            # ---- V3.3: pinned favorite on a panel ----
            await pg.click('[data-view="act"]'); await pg.click('[data-k=src] button[data-v="0"]')
            await pg.click('[data-pin][aria-label^="Pin Lifelink swing"]')
            check('Pin a shortcut to a seat', await pg.evaluate('__lf.S.players[0].pin && __lf.S.players[0].pin.name') == 'Lifelink swing')
            await pg.keyboard.press('Escape')
            check('Pinned star shows on that panel only', await pg.is_visible('.p[data-i="0"] .pin-top') and not await pg.is_visible('.p[data-i="1"] .pin-top'))
            l0 = await lives(pg)
            await pg.click('.p[data-i="0"] .pin-top', force=True)
            await pg.wait_for_selector('.quick #apply')
            pv = await pg.inner_text('.pv')
            await pg.click('#apply'); await pg.wait_for_timeout(300)
            l1 = await lives(pg)
            n = len(l0)
            exp = [str(int(l0[0]) + 3 * (n - 1))] + [str(int(x) - 3) for x in l0[1:]]
            check('Pinned action applies in 2 taps with a preview', l1 == exp and '→' in pv, f'{l0} → {l1}')
            await pg.click('#toast button'); await pg.wait_for_timeout(200)
            check('Pinned action undoes in one tap', await lives(pg) == l0)
            await pg.click('#orb', force=True); await pg.click('[data-view="game"]')

            # new 6-player game, load deck into seat 5
            await pg.click('.seg[data-k=n] button[data-v="6"]'); await pg.click('#ng'); await pg.click('#ng')
            await pg.wait_for_timeout(500)
            kept = await pg.evaluate('__lf.S.players[0].cmds[0] && __lf.S.players[0].cmds[0].id')
            check('New game keeps seat commanders and decks', kept == 'a2')
            await open_seat(pg, 5)
            deck_id = await pg.evaluate('__lf.D[0].id')
            await pg.select_option('[data-deckpick="5"]', deck_id)
            await pg.wait_for_timeout(600)
            s5 = await pg.evaluate('__lf.S.players[5]')
            sel_ok =  s5['cmds'][0]['id'] == 'a2' and s5['deckId'] == deck_id and await pg.locator('.p[data-i="5"] .art img').count() == 1
            check('Select a saved deck for a seat when starting a game', sel_ok)

            # ---- QA regression: the same partner deck on two seats ----
            await open_seat(pg, 1); await pg.click('[data-savedeck="1"]')
            pid = await pg.evaluate('__lf.S.players[1].deckId')
            await open_seat(pg, 4)
            await pg.fill('[data-name="4"]', 'Bob')
            await pg.click('[data-col="4:5"]')
            await pg.select_option('[data-deckpick="4"]', pid); await pg.wait_for_timeout(500)
            s4 = await pg.evaluate('__lf.S.players[4]')
            check('Loading a deck keeps the receiving player\'s name', s4['name'] == 'Bob' and len(s4['cmds']) == 2, s4['name'])
            check('Loading a deck keeps a manually chosen accent', s4['c'] == 5, str(s4['c']))
            check('Restoring the deck\'s saved name is an explicit option', await pg.locator('[data-usename="4"]').count() == 1)
            await pg.keyboard.press('Escape')
            await pg.click('#orb', force=True); await pg.click('[data-view="act"]'); await pg.click('[data-k=src] button[data-v="2"]')
            await pg.locator('[data-pin]').first.click(); await pg.keyboard.press('Escape'); await pg.wait_for_timeout(200)
            pin_side = await pg.evaluate("""(()=>{const b=document.querySelector('.p[data-i="2"] .pin-in');if(!b||b.hidden)return 'hidden';const r=b.getBoundingClientRect();const e=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);
              const p=document.querySelector('.p[data-i="2"]'),up=p.querySelector('.hit.up').getBoundingClientRect(),dn=p.querySelector('.hit.dn').getBoundingClientRect();
              const a=document.elementFromPoint(up.x+up.width/2,up.y+up.height/2),c=document.elementFromPoint(dn.x+dn.width/2,dn.y+dn.height/2);
              return (e&&e.closest('.pin-in')===b?'ok':'blocked')+'/'+(a&&a.closest('.hit.up')&&c&&c.closest('.hit.dn')?'hits-ok':'hits-blocked')})()""")
            check('390×844: pinned star fits the compact side seat without covering + or −', pin_side == 'ok/hits-ok', pin_side)
            await pg.evaluate("document.querySelector('.p[data-i=\"2\"] .chip[data-m=cmd]').click()")
            probe_js = '''(()=>{const c=document.querySelector('.p[data-i="2"] .cmd');const tiles=[...c.querySelectorAll('.tadd[data-k]')];
              const labels=tiles.map(t=>t.querySelector('.tn').textContent+'|'+t.querySelector('.tw').textContent);
              const hit=(el,sel)=>{el.scrollIntoView({block:'nearest',inline:'nearest'});const r=el.getBoundingClientRect();const e=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return !!(e&&e.closest(sel)===el)};
              const ok=tiles.map(t=>hit(t,'.tadd')),sub=[...c.querySelectorAll('.tsub')].map(t=>hit(t,'.tsub'));c.scrollTop=0;
              return {n:tiles.length,labels,unique:new Set(labels).size===labels.length,reach:ok.every(Boolean)&&sub.every(Boolean)}})()'''
            for w, h in [(1363, 936), (390, 844), (844, 390)]:
                await pg.set_viewport_size({'width': w, 'height': h}); await pg.wait_for_timeout(400)
                pr = await pg.evaluate(probe_js)
                await pg.screenshot(path=f'{OUT}/cmd-side-{w}x{h}.png')
                check(f'{w}×{h}: side-seat damage picker — every source and − button reachable', pr['n'] == 7 and pr['reach'], f"{pr['n']} sources")
                check(f'{w}×{h}: duplicate decks show distinct source labels (player + seat)', pr['unique'], ' / '.join(pr['labels'][:4]))
            await pg.set_viewport_size({'width': 390, 'height': 844}); await pg.wait_for_timeout(300)
            await pg.evaluate("document.querySelector('.p[data-i=\"2\"] .tadd[data-k=\"4\"]').click()")
            v2 = await pg.evaluate('__lf.V[2].cmd')
            check('Damage goes to the chosen seat\'s commander only', v2.get('4') == 1 and not v2.get('1'), json.dumps(v2))
            await pg.click('#orb', force=True); await pg.click('[data-view="hist"]')
            htitle = await pg.inner_text('.tx .th b')
            await pg.locator('[data-u]').nth(0).click()
            u = await pg.evaluate('__lf.V[2].cmd["4"]||0')
            await pg.locator('[data-u]').nth(0).click()
            r = await pg.evaluate('__lf.V[2].cmd["4"]||0')
            check('History names commander and player; undo/redo hit that source', 'Bob' in htitle and u == 0 and r == 1, f'{htitle} · undo→{u} redo→{r}')
            await pg.keyboard.press('Escape')
            await pg.evaluate("document.querySelector('.p[data-i=\"2\"] .chip[data-m=life]').click()")

            # ---- layouts 2–6: readability and touch ----
            for n in (6, 5, 4, 3, 2):
                await pg.evaluate(f'''(()=>{{const S=__lf.S;}})()''')
                await pg.click('#orb', force=True); await pg.click('[data-view="game"]')
                await pg.click(f'.seg[data-k=n] button[data-v="{n}"]'); await pg.click('#ng'); await pg.click('#ng')
                await pg.wait_for_timeout(900)
                await pg.screenshot(path=f'{OUT}/layout-{n}.png')
                if n in (4, 2):
                    sp = await pg.evaluate('''(()=>{const a=document.querySelector('.p[data-i="1"] .art');return {stack:a.classList.contains('stack'),cards:a.querySelectorAll('img.card').length,imgs:a.querySelectorAll('img').length}})()''')
                    want = {'stack': True, 'cards': 2, 'imgs': 2} if n == 4 else {'stack': True, 'cards': 0, 'imgs': 2}
                    check(f'{n} players: partner art picks the best fit automatically ({"stacked whole cards" if n == 4 else "stacked art"})', sp == want, json.dumps(sp))
                probe = await pg.evaluate('''(()=>{const out=[];document.querySelectorAll('.p').forEach(p=>{
                    const up=p.querySelector('.hit.up').getBoundingClientRect(),dn=p.querySelector('.hit.dn').getBoundingClientRect();
                    const cu=document.elementFromPoint(up.x+up.width/2,up.y+up.height/2),cd=document.elementFromPoint(dn.x+dn.width/2,dn.y+dn.height/2);
                    const b=p.querySelector('.num b').getBoundingClientRect(),pr=p.getBoundingClientRect();
                    const inside=b.left>=pr.left-1&&b.right<=pr.right+1&&b.top>=pr.top-1&&b.bottom<=pr.bottom+1;
                    out.push({touch:!!(cu&&cu.closest('.hit.up')&&cd&&cd.closest('.hit.dn')),inside,art:p.classList.contains('has-art'),
                      scrim:getComputedStyle(p.querySelector('.scrim')).opacity,shadow:getComputedStyle(p.querySelector('.num b')).textShadow!=='none'})});return out})()''')
                touch_ok = all(x['touch'] for x in probe)
                read_ok = all(x['inside'] and x['shadow'] and (not x['art'] or x['scrim'] == '1') for x in probe)
                check(f'{n} players: touch zones reachable over the artwork', touch_ok, json.dumps([x['touch'] for x in probe]))
                check(f'{n} players: life totals inside panel, glow and scrim present', read_ok, f"{sum(x['art'] for x in probe)} panels with art")

            # landscape phone: 5–6 players switch to two facing rows
            await pg.set_viewport_size({'width': 844, 'height': 390})
            for n in (6, 5):
                await pg.click('#orb', force=True); await pg.click('[data-view="game"]')
                await pg.click(f'.seg[data-k=n] button[data-v="{n}"]'); await pg.click('#ng'); await pg.click('#ng')
                await pg.wait_for_timeout(700)
                await pg.screenshot(path=f'{OUT}/layout-{n}-landscape.png')
                rots = await pg.eval_on_selector_all('.p', 'e=>e.map(x=>x.dataset.r)')
                probe = await pg.evaluate('''(()=>[...document.querySelectorAll('.p')].map(p=>{const up=p.querySelector('.hit.up').getBoundingClientRect(),dn=p.querySelector('.hit.dn').getBoundingClientRect();
                  const cu=document.elementFromPoint(up.x+up.width/2,up.y+up.height/2),cd=document.elementFromPoint(dn.x+dn.width/2,dn.y+dn.height/2);return !!(cu&&cu.closest('.hit.up')&&cd&&cd.closest('.hit.dn'))}))()''')
                check(f'Landscape {n} players: two facing rows, every touch zone reachable', '90' not in rots and '-90' not in rots and all(probe), f'{rots} {probe}')
            await pg.set_viewport_size({'width': 390, 'height': 844}); await pg.wait_for_timeout(500)
            check('Rotating back to portrait restores side seats', '90' in await pg.eval_on_selector_all('.p', 'e=>e.map(x=>x.dataset.r)'))

            # ---- V3.2: hidden seats keep their setup across player-count changes ----
            await pg.click('#orb', force=True); await pg.click('[data-view="game"]')
            await pg.click('.seg[data-k=n] button[data-v="6"]'); await pg.click('#ng'); await pg.click('#ng'); await pg.wait_for_timeout(400)
            await open_seat(pg, 3)
            await pg.fill('[data-name="3"]', 'Retain Me')
            await pg.select_option('[data-deckpick="3"]', await pg.evaluate('__lf.D[0].id')); await pg.wait_for_timeout(300)
            await pg.set_input_files('[data-art="3"]', '/tmp/upload.jpg'); await pg.wait_for_timeout(600)
            before3 = await pg.evaluate('(({name,deckId,cmds,art})=>({name,deckId,cmd:cmds[0]&&cmds[0].id,art:!!art}))(__lf.S.players[3])')
            await pg.click('.seg[data-k=n] button[data-v="2"]'); await pg.click('#ng'); await pg.click('#ng'); await pg.wait_for_timeout(400)
            await pg.click('#orb', force=True); await pg.click('[data-view="game"]')
            await pg.click('.seg[data-k=n] button[data-v="6"]'); await pg.click('#ng'); await pg.click('#ng'); await pg.wait_for_timeout(400)
            after3 = await pg.evaluate('(({name,deckId,cmds,art})=>({name,deckId,cmd:cmds[0]&&cmds[0].id,art:!!art}))(__lf.S.players[3])')
            check('Shrinking to 2 players and back keeps seat 4\'s name, deck and art', after3 == before3 and after3['name'] == 'Retain Me', f'{before3} → {after3}')
            await pg.reload(); await pg.wait_for_timeout(500)
            check('Seat bank survives a reload', await pg.evaluate('__lf.S.bank.length') == 6 and await pg.evaluate('__lf.S.players[3].name') == 'Retain Me')

            # ---- V3.2: commander pairing rules ----
            await open_seat(pg, 4)
            await pick(pg, 4, 0, 'krenko')
            if not await pg.evaluate('__lf.S.players[4].partner'): await pg.click('[data-partner="4"]')
            await pg.click('[data-find="4:1"]')
            hint = await pg.inner_text('#pst')
            await pg.fill('#q', 'thrasios'); await pg.wait_for_function("document.querySelector('#res').innerText.includes('Thrasios')")
            tag = await pg.inner_text('#res .badp')
            check('Picker explains a commander with no partner ability', 'no partner ability' in hint, hint)
            check('Illegal pair is labelled in results', 'Not a legal pair' in tag, tag)
            await pg.click('[data-res="0"]'); await pg.wait_for_selector('#prn .pt'); await pg.click('[data-print="-1"]')
            warn = await pg.inner_text('.warnbox')
            n_before = await pg.evaluate('__lf.S.players[4].cmds.map(c=>c.name).join("+")')
            check('Choosing an illegal pair asks first and changes nothing yet', 'Not a legal commander pair' in warn and 'Thrasios' not in n_before, warn.replace(chr(10), ' ')[:90])
            await pg.click('[data-pairok]'); await pg.wait_for_selector('details[data-pe="4"][open]')
            cas = await pg.evaluate('__lf.S.players[4].cmds[1].casual')
            check('Explicit override marks the seat as a casual pair', cas and 'Casual pair' in await pg.inner_text('details[data-pe="4"]'))
            await open_seat(pg, 1)
            check('Valid partners say why they qualify', 'Legal pair: Both have Partner' in await pg.inner_text('details[data-pe="1"]'))
            await open_seat(pg, 5)
            await pg.click('[data-rmc="5:0"]')
            await pick(pg, 5, 0, 'pir')
            if not await pg.evaluate('__lf.S.players[5].partner'): await pg.click('[data-partner="5"]')
            await pg.click('[data-find="5:1"]'); await pg.fill('#q', 'toothy')
            await pg.wait_for_function("document.querySelector('#res').innerText.includes('Toothy')")
            qpw = [u for u, _ in mock.api_log if 'cards/search' in u][-1]
            okt = await pg.inner_text('#res .okp')
            check('"Partner with" searches only its named partner and marks it legal', '!%22Toothy' in qpw and 'Legal pair' in okt, qpw[:120])

            # ---- V3.2: choose own image or commander art ----
            await pg.keyboard.press('Escape')
            await open_seat(pg, 2)
            await pick(pg, 2, 0, 'wilson')
            await pg.set_input_files('[data-art="2"]', '/tmp/upload.jpg'); await pg.wait_for_timeout(600)
            src_own = await pg.evaluate("document.querySelector('.p[data-i=\"2\"] .art img').src.slice(0,5)")
            check('Uploading an image shows it, even with commander art set', src_own == 'data:', src_own)
            await pg.click('[data-artuse="2:cmd"]'); await pg.wait_for_timeout(600)
            src_cmd = await pg.evaluate("document.querySelector('.p[data-i=\"2\"] .art img').src.slice(0,5)")
            await pg.click('[data-artuse="2:own"]'); await pg.click('[data-savedeck="2"]')
            did = await pg.evaluate('__lf.S.players[2].deckId')
            await open_seat(pg, 0)
            await pg.select_option('[data-deckpick="0"]', did); await pg.wait_for_timeout(500)
            src_recv = await pg.evaluate("document.querySelector('.p[data-i=\"0\"] .art img').src.slice(0,5)")
            check('Panel art switch works both ways and carries over with the deck', src_cmd in ('blob:', 'https') and src_recv == 'data:', f'{src_cmd} / {src_recv}')
            await pg.keyboard.press('Escape')
            # ---- regression: transaction engine, undo out of order, recovery ----
            await pg.click('#orb', force=True); await pg.click('[data-view="game"]')
            await pg.click('.seg[data-k=n] button[data-v="4"]'); await pg.click('#ng'); await pg.click('#ng'); await pg.wait_for_timeout(400)
            await pg.click('.p[data-i="2"] .chip[data-m=poison]')
            await pg.dispatch_event('.p[data-i="2"] .hit.up', 'click', {'detail': 0})
            await pg.wait_for_timeout(1700)
            await pg.dispatch_event('.p[data-i="2"] .hit.dn', 'click', {'detail': 0})
            await pg.click('#orb', force=True); await pg.click('[data-view="hist"]')
            await pg.locator('[data-u]').nth(1).click(); await pg.locator('[data-u]').nth(0).click()
            V = await pg.evaluate('__lf.V[2].poison')
            check('Undo out of order keeps poison consistent', V == 0, str(V))
            await pg.locator('[data-u]').nth(1).click()
            check('Redo restores the change', await pg.evaluate('__lf.V[2].poison') == 1)
            await pg.click('[data-view="act"]'); await pg.click('[data-k=src] button[data-v="1"]'); await pg.click('[data-type="cmd"]')
            check('Commander action offers both partner commanders by name', 'Kraum' in await pg.inner_text('.g2.sp') and 'Tymna' in await pg.inner_text('.g2.sp'))
            await pg.click('[data-part="1"]'); await pg.fill('#amt', '21'); await pg.click('[data-mode="pick"]') if await pg.locator('[data-mode="pick"]').count() else None
            await pg.click('[data-k=pick] button[data-v="0"]'); await pg.click('[data-k=pick] button[data-v="2"]'); await pg.click('[data-k=pick] button[data-v="3"]')
            await pg.click('[data-k=pick] button[data-v="0"]')
            await pg.click('#apply'); await pg.wait_for_timeout(300)
            dead0 = await pg.evaluate("document.querySelector('.p[data-i=\"0\"]').classList.contains('dead')")
            key = await pg.evaluate('Object.keys(__lf.V[0].cmd)')
            check('21 partner commander damage is lethal and tracked per partner', dead0 and key == ['1b'], str(key))
            before = await lives(pg)
            await pg.reload(); await pg.wait_for_timeout(600)
            check('Game recovers after reload', await lives(pg) == before, str(before))
            check('Orb hint stays hidden after the orb has been used', not await pg.is_visible('#hint'))

            # multi-touch with two fingers on different seats
            cdp = await ctx.new_cdp_session(pg)
            boxA = await pg.locator('.p[data-i="3"] .hit.up').bounding_box(); boxB = await pg.locator('.p[data-i="2"] .hit.up').bounding_box()
            l0 = await lives(pg)
            pts = [{'x': boxA['x'] + boxA['width'] / 2, 'y': boxA['y'] + boxA['height'] * 0.6, 'id': 1}, {'x': boxB['x'] + boxB['width'] / 2, 'y': boxB['y'] + boxB['height'] * 0.6, 'id': 2}]
            await cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': pts}); await pg.wait_for_timeout(900)
            await cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
            l1 = await lives(pg)
            check('Two fingers hold-to-count on two seats at once', int(l1[3]) > int(l0[3]) + 2 and int(l1[2]) > int(l0[2]) + 2, f'{l0} → {l1}')

            # ---- offline ----
            await ctx.set_offline(True); mock.mode = 'offline'
            await pg.reload(); await pg.wait_for_timeout(900)
            title = await pg.title()
            offline_art = await pg.evaluate('''[...document.querySelectorAll('.art img')].map(i=>i.naturalWidth>0)''')
            await pg.dispatch_event('.p[data-i="3"] .hit.dn', 'click', {'detail': 0})
            l2 = await lives(pg)
            check('Offline: app opens from the service worker and play continues', title == 'Lifeforge' and int(l2[3]) == int(l1[3]) - 1)
            check('Offline: cached commander art still shows', len(offline_art) > 0 and all(offline_art), str(offline_art))
            await open_seat(pg, 2)
            await pg.click('[data-find="2:0"]'); await pg.fill('#q', 'zzzz'); await pg.wait_for_timeout(3200)
            check('Offline: search explains it needs a connection', 'offline' in (await pg.inner_text('#pst')).lower() and 'game keeps working' in (await pg.inner_text('#pst')).lower(), await pg.inner_text('#pst'))
            await pg.fill('#q', 'atraxa'); await pg.wait_for_timeout(900)
            check('Offline: earlier searches still answer from cache', "Atraxa" in await pg.inner_text('#res'))
            await ctx.set_offline(False); mock.mode = 'ok'
            await pg.click('[data-pback]'); await pg.click('#x')

            # ---- API failures ----
            await open_seat(pg, 2); await pg.click('[data-find="2:0"]')
            mock.mode = '500'; await pg.fill('#q', 'brand new'); await pg.wait_for_timeout(1000)
            m500 = await pg.inner_text('#pst')
            mock.mode = '429'; await pg.fill('#q', 'another one'); await pg.wait_for_timeout(4200)
            m429 = await pg.inner_text('#pst')
            n429 = len([u for u, _ in mock.api_log if 'another' in u])
            check('API error shows a message, game unaffected', 'error' in m500.lower(), m500)
            check('Rate limit (429): backs off, retries, then explains', 'busy' in m429.lower() and n429 == 3, f'{n429} tries · {m429}')
            mock.mode = 'img404'; await pg.fill('#q', 'esika'); await pg.wait_for_timeout(900)
            mock.mode = 'ok'
            await pg.click('[data-pback]'); await pg.click('#x')
            # art failure on a fresh seat: clear caches and force a missing image
            await pg.evaluate('''(async()=>{const S=__lf.S;S.players[2].art='';S.players[2].artUse='cmd';S.players[2].cmds=[{id:'zz',name:'Missing Art',type:'Legendary Creature',ci:['R'],set:'X',setName:'X',cn:'1',rel:'2020',uri:'',prints:'',kw:[],oracle:'',face:0,faces:[{name:'Missing Art',type:'',artist:'Nobody',art:'https://cards.scryfall.io/art_crop/front/z/z/missing.jpg',normal:'',small:''}]}];localStorage.setItem('lifeforge-v1',JSON.stringify(S))})()''')
            mock.mode = 'img404'
            await pg.reload(); await pg.wait_for_timeout(1200)
            has = await pg.evaluate("document.querySelector('.p[data-i=\"2\"]').classList.contains('has-art')")
            await pg.dispatch_event('.p[data-i="2"] .hit.dn', 'click', {'detail': 0})
            check('Missing artwork falls back cleanly and play continues', not has and not errors, f'has-art={has}')
            mock.mode = 'ok'

            # upload fallback still works
            from PIL import Image
            Image.new('RGB', (900, 600), (40, 120, 200)).save('/tmp/upload.jpg')
            await open_seat(pg, 2)
            await pg.click('[data-rmc="2:0"]')
            await pg.set_input_files('[data-art="2"]', '/tmp/upload.jpg'); await pg.wait_for_timeout(600)
            check('Manual image upload still works as a fallback', await pg.locator('.p[data-i="2"] .art img').count() == 1)
            await pg.click('#x')
            # ---- V3.4: commander tax, monarch/initiative, dice ----
            await pg.click('#orb', force=True); await pg.click('[data-view="game"]'); await pg.click('#ng'); await pg.click('#ng'); await pg.wait_for_timeout(400)
            await pg.evaluate("document.querySelector('.p[data-i=\"1\"] .chip[data-m=cmd]').click()")
            for sel in ('[data-tax="0"]', '[data-tax="0"]', '[data-tax="1"]', '[data-taxm="1"]'):
                await pg.evaluate('s=>document.querySelector(s).click()', '.p[data-i="1"] ' + sel)
            tax = await pg.evaluate('__lf.S.players[1].tax')
            ttxt = await pg.inner_text('.p[data-i="1"] .tile.own')
            check('Commander tax counts casts per commander (+2 each)', tax[:2] == [2, 0] and '+4' in ttxt, f'{tax} · {ttxt[:30]}')
            await pg.evaluate("document.querySelector('.p[data-i=\"1\"] .chip[data-m=life]').click()")
            await pg.click('#orb', force=True); await pg.click('[data-view="game"]')
            await pg.click('[data-tok="monarch"] button[data-v="1"]'); await pg.click('[data-tok="initiative"] button[data-v="3"]')
            mon = await pg.evaluate("[...document.querySelectorAll('.p')].map(p=>[...p.querySelectorAll('.tok')].map(t=>t.title).join('+'))")
            check('Monarch and Initiative badges show on the right seats', mon[1] == 'Monarch' and mon[3] == 'Initiative' and mon[0] == '' and mon[2] == '', str(mon))
            await pg.click('[data-roll="20"]'); d20 = await pg.inner_text('#toast span')
            await pg.click('[data-roll="coin"]'); coin = await pg.inner_text('#toast span')
            import re as _re
            mm = _re.match(r'd20: (\d+)$', d20)
            check('Dice and coin', bool(mm) and 1 <= int(mm.group(1)) <= 20 and coin in ('Coin: Heads', 'Coin: Tails'), f'{d20} / {coin}')

            # ---- V3.4: last one standing → recap card → history ----
            await pg.click('[data-view="act"]'); await pg.click('[data-k=src] button[data-v="0"]')
            await pg.click('[data-type="lose"]'); await pg.fill('#amt', '99'); await pg.click('[data-mode="opps"]'); await pg.click('#apply')
            await pg.wait_for_selector('#endbar [data-endnow]', timeout=6000)
            prompt = await pg.inner_text('#endbar span')
            check('Last one standing is detected and offers the recap', 'last one standing' in prompt, prompt)
            await pg.click('#endbar [data-endnow]')
            await pg.wait_for_function("document.querySelector('#cardimg') && document.querySelector('#cardimg').naturalWidth===1080", timeout=8000)
            card = await pg.evaluate("(()=>{const i=document.querySelector('#cardimg');return {w:i.naturalWidth,h:i.naturalHeight,src:i.src.slice(0,5),win:document.querySelector('[data-k=win] [aria-pressed=true]').textContent}})()")
            check('Recap card renders as a 1080×1350 image with the winner preselected', card['w'] == 1080 and card['h'] == 1350 and card['src'] == 'blob:' and card['win'] == await pg.evaluate('__lf.S.players[0].name'), json.dumps(card))
            await pg.screenshot(path=f'{OUT}/recap-card-view.png')
            data = await pg.evaluate("(()=>{const i=document.querySelector('#cardimg');const c=document.createElement('canvas');c.width=i.naturalWidth;c.height=i.naturalHeight;c.getContext('2d').drawImage(i,0,0);return c.toDataURL('image/png')})()")
            import base64
            open(f'{OUT}/recap-card.png', 'wb').write(base64.b64decode(data.split(',')[1]))
            async with pg.expect_download() as dl:
                await pg.click('#dl')
            check('Save image downloads lifeforge-recap.png', (await dl.value).suggested_filename == 'lifeforge-recap.png')
            old_src = await pg.evaluate("document.querySelector('#cardimg').src")
            await pg.click('[data-k=win] button[data-v="1"]')
            await pg.wait_for_function("o => { const i=document.querySelector('#cardimg'); return i && i.src && i.src!==o && i.naturalWidth===1080 }", arg=old_src, timeout=8000)
            check('Changing the winner redraws the card', await pg.evaluate("document.querySelector('[data-k=win] [aria-pressed=true]').dataset.v") == '1' and await pg.evaluate("document.querySelector('#cardimg').naturalWidth") == 1080)
            await pg.click('[data-k=win] button[data-v="0"]'); await pg.wait_for_timeout(600)
            await pg.click('#finish'); await pg.wait_for_timeout(500)
            g0 = await pg.evaluate("JSON.parse(localStorage.getItem('lifeforge-games'))[0]")
            fresh_l = await lives(pg)
            check('Finishing saves the game with winner and recorded awards, then starts fresh', g0['winner'] == 0 and any(a[0] == 'Biggest swing' for a in g0['awards']) and all(x == fresh_l[0] for x in fresh_l), f"{[a[0] for a in g0['awards']]} · {fresh_l}")
            check('New game clears tax, Monarch and Initiative', await pg.evaluate('__lf.S.monarch==null&&__lf.S.initiative==null&&__lf.S.players[1].tax[0]===0'))
            await pg.click('#orb', force=True); await pg.click('[data-view="game"]')
            past = await pg.inner_text('.dl')
            check('Past games shows a win count', '1 win' in past, past)
            # ---- V3.4.1: QA regressions ----
            # manual end with everyone alive: no preselected winner, nothing saved until the table chooses
            await pg.click('#endg')
            await pg.wait_for_selector('[data-k=win]')
            pre = await pg.evaluate("document.querySelectorAll('[data-k=win] [aria-pressed=true]').length")
            dis = await pg.evaluate("document.querySelector('#finish').disabled && document.querySelector('#share').disabled")
            check('Manual end with several alive: no winner preselected, save disabled', pre == 0 and dis, f'preselected={pre}')
            await pg.click('[data-k=win] button[data-v="-1"]')
            await pg.wait_for_function("document.querySelector('#cardimg') && document.querySelector('#cardimg').naturalWidth===1080", timeout=8000)
            await pg.click('#finish'); await pg.wait_for_timeout(400)
            g0 = await pg.evaluate("JSON.parse(localStorage.getItem('lifeforge-games'))[0]")
            await pg.click('#orb', force=True); await pg.click('[data-view="game"]')
            pastx = await pg.inner_text('.tl')
            check('"No winner" saves a draw that does not count as a win', g0['winner'] == -1 and 'No winner' in pastx and '1 win' in await pg.inner_text('.dl'))
            # long award text + two players sharing an accent
            await pg.evaluate("document.querySelector('[data-col=\"1:0\"]').click()")
            await pg.click('[data-view="act"]'); await pg.click('[data-k=src] button[data-v="0"]')
            await pg.click('[data-type="dmg"]'); await pg.fill('#amt', '4'); await pg.click('[data-mode="opps"]')
            if not await pg.evaluate('__lf.S.players[0].cmds.length'): pass
            await pg.click('#ll') if await pg.locator('#ll[aria-pressed=false]').count() else None
            await pg.fill('#scn', 'Lifelink swing through the whole table with a deliberately long name'); await pg.click('#scsave')
            await pg.click('#apply'); await pg.wait_for_timeout(300)
            await pg.evaluate("document.querySelector('.p[data-i=\"2\"] .chip[data-m=cmd]').click()")
            await pg.evaluate("document.querySelector('.p[data-i=\"2\"] .tadd[data-k=\"1\"]').click()")
            await pg.evaluate("document.querySelector('.p[data-i=\"2\"] .chip[data-m=life]').click()")
            # knock out everyone but seat 0 → persistent bar
            await pg.click('#orb', force=True); await pg.click('[data-view="act"]'); await pg.click('[data-k=src] button[data-v="0"]')
            await pg.click('[data-type="lose"]'); await pg.fill('#amt', '99'); await pg.click('[data-mode="opps"]'); await pg.click('#apply')
            await pg.wait_for_timeout(5600)
            check('Last-one-standing Recap stays on the table after the toast fades', await pg.is_visible('#endbar [data-endnow]'))
            await pg.click('#orb', force=True); await pg.click('[data-view="hist"]'); await pg.click('#undolast'); await pg.keyboard.press('Escape'); await pg.wait_for_timeout(200)
            gone = not await pg.is_visible('#endbar')
            await pg.click('#orb', force=True); await pg.click('[data-view="hist"]'); await pg.locator('[data-u]').first.click(); await pg.keyboard.press('Escape'); await pg.wait_for_timeout(200)
            back = await pg.is_visible('#endbar')
            check('Undo that revives a player removes the Recap bar; redo brings it back', gone and back)
            await pg.click('#endbar [data-endnow]')
            await pg.wait_for_function("document.querySelector('#cardimg') && document.querySelector('#cardimg').naturalWidth===1080", timeout=8000)
            lc = await pg.evaluate('__lf.card')
            data = await pg.evaluate("(()=>{const i=document.querySelector('#cardimg');const c=document.createElement('canvas');c.width=i.naturalWidth;c.height=i.naturalHeight;c.getContext('2d').drawImage(i,0,0);return c.toDataURL('image/png')})()")
            import base64
            open(f'{OUT}/recap-card-qa.png', 'wb').write(base64.b64decode(data.split(',')[1]))
            check('Long awards wrap and stay above the footer', 'Biggest swing' in lc['awards'] and lc['bottom'] <= lc['limit'], json.dumps(lc))
            await pg.click('#finish'); await pg.wait_for_timeout(400)
            check('Saving the game clears the Recap bar', not await pg.is_visible('#endbar'))
            await pg.keyboard.press('Escape')
            await pg.screenshot(path=f'{OUT}/final.png')
            check('No JavaScript errors during the run', not errors, '; '.join(errors[:3]))
            await b.close()
    finally:
        srv.terminate()
    passed = sum(1 for r in results if r[1])
    print(f'\n{passed}/{len(results)} checks passed')
    with open(os.path.join(os.path.dirname(__file__), 'results.json'), 'w') as f:
        json.dump([{'check': n, 'pass': ok, 'detail': d} for n, ok, d in results], f, indent=1)

asyncio.run(main())
