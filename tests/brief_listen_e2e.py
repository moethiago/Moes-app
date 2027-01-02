#!/usr/bin/env python3
"""The Listen button in the news app, in a real browser at iPhone sizes. Serves the repo itself, so it tests the exact files.
   python3 tests/brief_listen_e2e.py [folder for pictures]"""
import functools, http.server, json, os, sys, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PICS = sys.argv[1] if len(sys.argv) > 1 else None
REAL = {n: open(os.path.join(ROOT, 'brief', n), encoding='utf8').read() for n in ('issue.json', 'listen.json')}
ok = bad = 0


def chk(name, v, got=''):
    global ok, bad
    ok, bad = ok + bool(v), bad + (not v)
    print('ok  ' if v else 'FAIL', name, '' if v else got)


class H(http.server.SimpleHTTPRequestHandler):
    """GitHub Pages answers part requests, and Safari needs them for sound"""
    def log_message(self, *a): pass
    def do_GET(self):
        p, r = self.translate_path(self.path), self.headers.get('Range')
        if r and os.path.isfile(p):
            d = open(p, 'rb').read(); a, _, b = r[6:].partition('-'); a = int(a or 0); b = min(int(b or len(d) - 1), len(d) - 1)
            self.send_response(206); self.send_header('Content-Type', self.guess_type(p)); self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Content-Range', f'bytes {a}-{b}/{len(d)}'); self.send_header('Content-Length', str(b - a + 1)); self.end_headers()
            try: self.wfile.write(d[a:b + 1])
            except OSError: pass
            return
        super().do_GET()


srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_port}/brief/'
issue, listen = json.loads(REAL['issue.json']), json.loads(REAL['listen.json'])
MIN = lambda l: round(listen[l]['s'] / 60)
STOPS = lambda l: [(q['s'], i[0], i[1] or i[2]) for q in listen[l]['p'] for i in q['i']]
NEXT_SEEN = lambda g: g.locator('.keys .ring').nth(1).is_visible()
ST = "(()=>{const a=document.getElementById('sound');return {p:a.paused,t:a.currentTime,d:a.duration,src:a.currentSrc&&a.hasAttribute('src')?a.getAttribute('src'):''}})()"

with sync_playwright() as p:
    for engine in ('chromium', 'webkit'):
        try: b = getattr(p, engine).launch(args=['--autoplay-policy=user-gesture-required'] if engine == 'chromium' else [])
        except Exception as e: print('--', engine, 'not here:', str(e).split('\n')[0][:80]); continue

        def page(w=390, h=844, ls=None, lj='real', ij=None, scheme='light', slow=0):
            c = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2, has_touch=True, is_mobile=engine == 'chromium', color_scheme=scheme)
            g = c.new_page(); g.errs, g.mp3 = [], []
            g.on('pageerror', lambda e: g.errs.append(str(e))); g.on('request', lambda r: '.mp3' in r.url and g.mp3.append(r.url))
            if ls: g.add_init_script(''.join(f"localStorage.setItem({json.dumps(k)},{json.dumps(json.dumps(v))});" for k, v in ls.items() if not None))
            if lj != 'real':
                def f(r):
                    r.fulfill(status=404, body='no') if lj is None else r.fulfill(body=lj if isinstance(lj, str) else json.dumps(lj), content_type='application/json')
                c.route('**/listen.json*', f)
            if ij: c.route('**/issue.json*', lambda r: r.fulfill(body=json.dumps(ij), content_type='application/json'))
            if slow: g.add_init_script("{const f=fetch;window.fetch=(u,o)=>String(u).includes('listen.json')?new Promise(r=>setTimeout(()=>r(f(u,o)),%d)):f(u,o)}" % slow)
            g.goto(URL); g.wait_for_selector('.dig,.night'); g.wait_for_timeout(300); return g
        st = lambda g: g.evaluate(ST)
        wide = lambda g: g.evaluate('document.documentElement.scrollWidth<=innerWidth')

        for w, h in ((375, 667), (390, 844), (430, 932)):
            g = page(w, h); B = g.locator('.slot .hear')
            chk(f'{engine} {w}: one Listen button, with the minutes', B.count() == 1 and 'Listen' in B.inner_text() and f'{MIN("en")} min' in B.inner_text(), B.all_inner_texts())
            chk(f'{engine} {w}: before he presses there is no next button', not g.locator('.slot .nx').is_visible())
            chk(f'{engine} {w}: silent, and nothing loaded before he presses', st(g)['p'] and not g.mp3 and not st(g)['src'], (st(g), g.mp3))
            chk(f'{engine} {w}: button at least 44 high, page not too wide', B.bounding_box()['height'] >= 44 and wide(g))
            chk(f'{engine} {w}: the brief is still there, 3 lines, 3 figures', g.locator('.dig').count() == 3 and g.locator('.fig>div').count() == 3)
            if PICS: g.screenshot(path=f'{PICS}/{engine}-{w}-home.png')
            g.context.close()

        g = page(); sound = g.evaluate("document.createElement('audio').canPlayType('audio/mpeg')!==''"); g.context.close()
        if not sound: print('--', engine, 'has no sound here (this machine lacks it, an iPhone does not): playing was NOT tested in it')
        else:
            g = page(); B, H2, IN = g.locator('.slot .hear'), g.locator('.play h2'), g.locator('.play .in')
            MAIN, NEXT, PREV = g.locator('.keys .main'), g.locator('.keys .ring').nth(1), g.locator('.keys .ring').nth(0)
            E = STOPS('en'); secs = list(dict.fromkeys(x[0] for x in E)); first = {k: next(x for x in E if x[0] == k) for k in secs}
            inapp = g.locator('.secs button').count()
            B.locator('.open').tap(); g.wait_for_timeout(2500); s = st(g)
            chk(f'{engine}: press, and the English sound plays', not s['p'] and s['t'] > .8 and s['src'].startswith('listen-en.mp3') and abs(s['d'] - listen['en']['s']) < 3, s)
            chk(f'{engine}: the listening page opens with every section of the app as a part', g.locator('.parts button').count() == len(secs) and inapp == len([k for k in secs if k != 'story']), (g.locator('.parts button').all_inner_texts(), inapp))
            chk(f'{engine}: it shows the section and the headline that is told now', IN.inner_text() == 'Top' and H2.inner_text() == E[0][2], (IN.inner_text(), H2.inner_text()))
            if PICS: g.screenshot(path=f'{PICS}/{engine}-listening.png', full_page=True)
            for n, k in enumerate(secs):
                g.locator('.parts button').nth(n).tap(); g.wait_for_timeout(450); s = st(g)
                chk(f'{engine}: tap the part {k}: jumps there and plays', not s['p'] and -.3 <= s['t'] - first[k][1] < 2 and H2.inner_text() == first[k][2] and g.locator('.parts [aria-current=true]').count() == 1, (s['t'], first[k][1], H2.inner_text()))
            g.locator('.parts button').nth(secs.index('football')).tap(); g.wait_for_timeout(300); n0 = E.index(first['football'])
            NEXT.tap(); g.wait_for_timeout(400); chk(f'{engine}: next: the next headline', H2.inner_text() == E[n0 + 1][2] and abs(st(g)['t'] - E[n0 + 1][1]) < 1.5, H2.inner_text())
            NEXT.tap(); g.wait_for_timeout(200); PREV.tap(); g.wait_for_timeout(400); chk(f'{engine}: before: the headline before', H2.inner_text() == E[n0 + 1][2], H2.inner_text())
            g.evaluate("t=>{document.getElementById('sound').currentTime=t}", E[n0 + 1][1] + 6); g.wait_for_timeout(300); PREV.tap(); g.wait_for_timeout(300); chk(f'{engine}: before, in the middle of a story: back to its start', H2.inner_text() == E[n0 + 1][2] and abs(st(g)['t'] - E[n0 + 1][1]) < 1.5, st(g))
            g.locator('.play input').evaluate("e=>{e.value=100;e.dispatchEvent(new Event('input',{bubbles:true}))}"); g.wait_for_timeout(300); want = [x for x in E if x[1] <= 100.3][-1]
            chk(f'{engine}: slide the bar: goes there', abs(st(g)['t'] - 100) < 1.5 and H2.inner_text() == want[2], (st(g), H2.inner_text()))
            MAIN.tap(); g.wait_for_timeout(300); a = st(g)['t']; g.wait_for_timeout(500); chk(f'{engine}: pause stops it and keeps the place', st(g)['p'] and st(g)['t'] == a and MAIN.get_attribute('aria-label') == 'Play')
            g.locator('.play input').evaluate("e=>{e.value=200;e.dispatchEvent(new Event('input',{bubbles:true}))}"); g.wait_for_timeout(300); chk(f'{engine}: slide while paused: stays paused', st(g)['p'] and abs(st(g)['t'] - 200) < 1.5, st(g))
            MAIN.tap(); g.wait_for_timeout(300); g.locator('.parts button').last.tap(); g.wait_for_timeout(300); chk(f'{engine}: last story: next is off', NEXT.is_disabled())
            g.locator('.parts button').nth(1).tap(); g.wait_for_timeout(300)
            g.locator('.head .ring').first.tap(); g.wait_for_timeout(400); s = st(g)
            chk(f'{engine}: back home it plays on, and the button shows the headline', not s['p'] and first[secs[1]][2][:20] in B.inner_text() and not g.locator('#now').is_visible(), B.inner_text())
            if PICS: g.screenshot(path=f'{PICS}/{engine}-playing.png')
            g.locator('.secs button').nth(1).tap(); g.wait_for_timeout(900); s2 = st(g)
            chk(f'{engine}: goes on while he reads a section, small player at the bottom', not s2['p'] and s2['t'] > s['t'] and g.locator('#now .hear').is_visible() and g.locator('.it').count() > 3, s2)
            g.locator('#now .nx').tap(); g.wait_for_timeout(400); chk(f'{engine}: next in the small player', E[E.index(first[secs[1]]) + 1][2][:20] in g.locator('#now').inner_text(), g.locator('#now').inner_text())
            if PICS: g.screenshot(path=f'{PICS}/{engine}-section.png')
            g.locator('.it .mk').first.tap(); g.wait_for_timeout(500)
            t, n = g.locator('#toast').bounding_box(), g.locator('#now').bounding_box()
            chk(f'{engine}: the Undo message and the player do not cover each other', g.locator('#toast').is_visible() and t['y'] + t['height'] <= n['y'], (t, n))
            g.locator('#now .ic').tap(); g.wait_for_timeout(300); a = st(g)['t']; g.wait_for_timeout(500)
            chk(f'{engine}: the small player pauses', st(g)['p'] and st(g)['t'] == a)
            g.locator('#now .open').tap(); g.wait_for_timeout(300); chk(f'{engine}: the small player opens the listening page, still paused', H2.count() == 1 and st(g)['p'] and not g.locator('#now').is_visible())
            g.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); g.wait_for_timeout(900); chk(f'{engine}: after the lock screen: same page, same place', H2.count() == 1 and st(g)['t'] == a)
            g.go_back(); g.wait_for_timeout(300); chk(f'{engine}: back: the section he was reading', g.locator('.it').count() > 3)
            g.go_back(); g.wait_for_timeout(300); B.locator('.ic').tap(); g.wait_for_timeout(700); chk(f'{engine}: carries on from there', not st(g)['p'] and st(g)['t'] > a)
            m = g.evaluate("navigator.mediaSession&&navigator.mediaSession.metadata&&navigator.mediaSession.metadata.title"); chk(f'{engine}: the lock screen gets the headline', m == E[E.index(first[secs[1]]) + 1][2], m)
            g.locator('.under .lang').tap(); g.wait_for_timeout(500); s = st(g)
            chk(f'{engine}: Arabic button stops the English and offers Arabic', s['p'] and not s['src'] and 'استمع' in B.inner_text() and str(MIN('ar')) in B.inner_text() and g.evaluate('document.documentElement.dir') == 'rtl', B.inner_text())
            if PICS: g.screenshot(path=f'{PICS}/{engine}-arabic.png')
            B.locator('.open').tap(); g.wait_for_timeout(1500); s = st(g); R = STOPS('ar')
            chk(f'{engine}: the Arabic sound plays', not s['p'] and s['src'].startswith('listen-ar.mp3') and abs(s['d'] - listen['ar']['s']) < 3, s)
            k = secs.index('motor'); g.locator('.parts button').nth(k).tap(); g.wait_for_timeout(500); r = next(x for x in R if x[0] == 'motor')
            arh = next(t['ar']['h'] for q in issue['sections'] for z in q['groups'] for t in z['stories'] if t['h'] == r[2])
            chk(f'{engine}: Arabic parts jump too, with Arabic headlines', -.3 <= st(g)['t'] - r[1] < 2 and H2.inner_text() == arh and 'المحركات' in g.locator('.parts').inner_text(), (st(g), H2.inner_text()))
            if PICS: g.screenshot(path=f'{PICS}/{engine}-listening-arabic.png', full_page=True)
            g.locator('.head .ring').first.tap(); g.wait_for_timeout(300); g.locator('.secs button').nth(2).tap(); g.wait_for_timeout(300); g.locator('#now .x').tap(); g.wait_for_timeout(300)
            chk(f'{engine}: x stops it and takes the small player away', st(g)['p'] and not st(g)['src'] and not g.locator('#now').is_visible())
            g.go_back(); g.wait_for_timeout(300); B.locator('.open').tap(); g.wait_for_timeout(1200); g.evaluate("(()=>{const a=document.getElementById('sound');a.currentTime=a.duration-.6})()"); g.wait_for_timeout(2200)
            chk(f'{engine}: at the end it stops, ready to start again', st(g)['p'] and not st(g)['src'] and g.locator('.play .times').inner_text().startswith('0:00'), g.locator('.play .times').inner_text())
            g.locator('.parts button').nth(3).tap(); g.wait_for_timeout(1500); r = next(x for x in R if x[0] == secs[3]); chk(f'{engine}: stopped, then a part: starts right there', not st(g)['p'] and -.3 <= st(g)['t'] - r[1] < 3, st(g))
            chk(f'{engine}: no errors on the page', not g.errs, g.errs); g.context.close()
            for w, h in ((320, 568), (375, 667), (430, 932)):
                for l in ('en', 'ar'):
                    g = page(w, h, ls={'majlis_lang': l}); g.locator('.slot .open').tap(); g.wait_for_timeout(700); q = g.evaluate("[...document.querySelectorAll('.keys button,.parts button,.play input')].map(e=>e.getBoundingClientRect().height)")
                    chk(f'{engine} {w} {l}: fits, and every button is at least 44 high', wide(g) and min(q) >= 44, q)
                    hh = g.evaluate("t=>{const h=document.querySelector('.play h2'),a=h.offsetHeight;let m=0;for(const x of t){h.textContent=x;m=Math.max(m,h.offsetHeight-a)}return m}", [x[2] for x in E]) if l == 'en' else 0
                    chk(f'{engine} {w} {l}: a long headline moves the buttons by two lines at most', hh <= 60, hh); g.context.close()
            # faults that an independent check found on 2 January 2027
            g = page(); g.locator('.slot .open').tap(); g.wait_for_timeout(700); g.locator('.parts button').nth(4).tap(); g.wait_for_timeout(700); t0 = st(g)['t']
            g.evaluate("document.getElementById('sound').dispatchEvent(new Event('error'))"); g.wait_for_timeout(300)
            chk(f'{engine}: the sound breaks: it says so and keeps the place', "didn't load" in g.locator('.play h2').inner_text() and g.locator('.play .times').inner_text().startswith(f'{int(t0 // 60)}:'), g.locator('.play').inner_text())
            g.locator('.keys .main').tap(); g.wait_for_timeout(1500); chk(f'{engine}: and carries on from there', not st(g)['p'] and -.5 <= st(g)['t'] - t0 < 4, (st(g), t0)); g.context.close()
            g = page(); g.locator('.slot .open').tap(); g.wait_for_timeout(700); g.context.route('**/issue.json*', lambda r: r.fulfill(body=json.dumps({**issue, 'built': 'at 3:00 pm Riyadh time'}), content_type='application/json'))
            g.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); g.wait_for_timeout(700); chk(f'{engine}: the issue is corrected while he listens: it plays on', not st(g)['p'] and g.locator('.parts button').count() > 0)
            g.evaluate("(()=>{const a=document.getElementById('sound');a.currentTime=a.duration-.4})()"); g.wait_for_timeout(2000); chk(f'{engine}: and when that sound ends he is not left on a dead page', g.locator('.play').count() == 0 and g.locator('.dig').count() == 3, g.locator('#app').inner_text()[:120]); g.context.close()
            g = page(); g.locator('.slot .open').tap(); g.wait_for_timeout(700); g.context.set_offline(True); g.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); g.wait_for_timeout(700)
            g.evaluate("document.getElementById('sound').dispatchEvent(new Event('error'))"); g.wait_for_timeout(300); chk(f'{engine}: no signal and the sound breaks: back to the news, not a dead page', g.locator('.dig').count() == 3 and g.locator('.play').count() == 0)
            g.context.set_offline(False); g.wait_for_timeout(1200); g.locator('.slot .open').tap(); g.wait_for_timeout(1200); chk(f'{engine}: signal back: he can listen again', not st(g)['p'] and g.locator('.parts button').count() > 0, st(g)); g.context.close()
            g = page(); g.evaluate("(()=>{window.H={};const m=navigator.mediaSession,f=m.setActionHandler.bind(m);m.setActionHandler=(k,h)=>{H[k]=h;f(k,h)}})()"); g.locator('.slot .open').tap(); g.wait_for_timeout(800)
            g.evaluate('H.pause({});H.pause({})'); g.wait_for_timeout(300); x1 = st(g)['p']; g.evaluate('H.play({});H.play({})'); g.wait_for_timeout(400); x2 = st(g)['p']; chk(f'{engine}: lock screen: pause twice stays paused, play twice plays', x1 and not x2, (x1, x2))
            g.evaluate('H.nexttrack({})'); g.wait_for_timeout(400); chk(f'{engine}: lock screen: next goes to the next headline', g.locator('.play h2').inner_text() == E[1][2], g.locator('.play h2').inner_text()); g.context.close()
            g = page(); g.context.route('**/*.mp3*', lambda r: None); g.locator('.slot .open').tap(); g.wait_for_timeout(600); chk(f'{engine}: slow signal: it says Loading', g.locator('.play .in').inner_text() == 'Loading', g.locator('.play .in').inner_text())
            g.locator('.parts button').nth(5).tap(); g.wait_for_timeout(200); chk(f'{engine}: a part tapped before the sound is there shows at once', g.locator('.parts [aria-current=true]').inner_text().startswith('Football'), g.locator('.parts').inner_text()[:80]); g.context.unroute_all() if hasattr(g.context, 'unroute_all') else None; g.context.close()
            old = {k: ({z: y for z, y in v.items() if z != 'p'} if isinstance(v, dict) else v) for k, v in listen.items()}
            g = page(lj=old); g.locator('.slot .open').tap(); g.wait_for_timeout(900); chk(f'{engine}: a sound without parts: still plays, no list, no error', not st(g)['p'] and g.locator('.parts').count() == 0 and not NEXT_SEEN(g) and not g.errs, g.errs); g.context.close()

        for name, lj in (('no sound today', None), ('sound of another issue', {**listen, 'issue': issue['issue'] - 1}), ('an improved issue without new sound', {**listen, 'built': 'at 1:00 pm Riyadh time'}), ('another date', {**listen, 'date': 'Thursday 31 December 2026'}), ('broken file', '{"issue":'), ('a strange address', {**listen, 'en': {'f': 'https://x.test/a.mp3', 's': 200}}), ('empty', 'null')):
            g = page(lj=lj); chk(f'{engine}: {name}: no button, news as always', g.locator('.hear').count() == 0 and g.locator('.dig').count() == 3 and not g.errs and g.locator('.slot').bounding_box()['height'] == 0, g.errs); g.context.close()
        g = page(lj={k: v for k, v in listen.items() if k != 'ar'}); chk(f'{engine}: only English made: English has the button', g.locator('.hear').count() == 1)
        g.locator('.under .lang').tap(); g.wait_for_timeout(300); chk(f'{engine}: only English made: Arabic has none', g.locator('.hear').count() == 0); g.context.close()
        if sound:
            g = page(); g.context.route('**/*.mp3*', lambda r: r.abort()); g.locator('.hear .open').tap(); g.wait_for_timeout(900)
            chk(f'{engine}: the sound does not load: says so, can press again', "didn't load" in g.locator('.play h2').inner_text() and not g.errs, (g.locator('.play').inner_text(), g.errs))
            g.context.unroute('**/*.mp3*'); g.locator('.keys .main').tap(); g.wait_for_timeout(1500); chk(f'{engine}: pressing again works', not st(g)['p'], st(g)); g.context.close()
        g = page(); g.locator('.hear .open').tap(); g.wait_for_timeout(600); g.context.set_offline(True)
        g.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); g.wait_for_timeout(900)
        chk(f'{engine}: signal lost while it plays: page and parts stay, no error', (not sound or g.locator('.parts button').count() == len(listen['en']['p'])) and not g.errs, g.errs); g.context.close()
        g = page(slow=2500); t0 = g.evaluate('performance.now()'); chk(f'{engine}: slow sound file: the news does not wait for it', g.locator('.dig').count() == 3 and t0 < 2400, t0)
        g.evaluate('scrollTo(0,300)'); y = g.locator('.dig').nth(1).bounding_box()['y']; g.wait_for_selector('.hear'); g.wait_for_timeout(200)
        chk(f'{engine}: the button comes later and what he reads stays where it is', abs(g.locator('.dig').nth(1).bounding_box()['y'] - y) < 3, (y, g.locator('.dig').nth(1).bounding_box()['y'])); g.context.close()
        if sound:
            g = page(); g.locator('.hear .ic').tap(); g.wait_for_timeout(700); g.locator('.keys .main').tap(); g.wait_for_timeout(200); g.locator('.head .ring').first.tap(); g.wait_for_timeout(300)
            ni, nl = {**issue, 'issue': issue['issue'] + 1, 'date': 'Sunday 3 January 2027'}, {**listen, 'issue': issue['issue'] + 1, 'date': 'Sunday 3 January 2027'}
            g.context.route('**/issue.json*', lambda r: r.fulfill(body=json.dumps(ni), content_type='application/json')); g.context.route('**/listen.json*', lambda r: r.fulfill(body=json.dumps(nl), content_type='application/json'))
            g.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); g.wait_for_timeout(900)
            chk(f'{engine}: a new issue: yesterday\'s sound is gone, the new one is offered', 'Listen' in g.locator('.hear').inner_text() and not st(g)['src'] and 'Sunday' in g.locator('.date').inner_text(), g.locator('.hear').inner_text()); g.context.close()
            g = page(); g.locator('.hear .open').tap(); g.wait_for_timeout(500); g.locator('.head .ring').first.tap(); g.wait_for_timeout(300); g.locator('.secs button').nth(1).tap(); g.wait_for_timeout(300)
            g.evaluate("document.getElementById('sound').dispatchEvent(new Event('error'))"); g.wait_for_timeout(200)
            chk(f'{engine}: the sound fails while he reads a section: it says so there', "didn't load" in g.locator('#now').inner_text(), g.locator('#now').inner_text())
            g.locator('#now .x').tap(); g.wait_for_timeout(200); chk(f'{engine}: and the x takes it away', not g.locator('#now').is_visible()); g.context.close()
            g = page(390, 700); g.locator('.hear .open').tap(); g.wait_for_timeout(300); g.locator('.head .ring').first.tap(); g.wait_for_timeout(300); g.locator('.secs button').nth(1).tap(); g.wait_for_timeout(300)
            hid = g.evaluate("(()=>{const n=document.getElementById('now').getBoundingClientRect().top;for(const e of [...document.querySelectorAll('.it')].slice(3)){const q=e.querySelector('.short'),h=q&&q.getBoundingClientRect();if(q&&h.height<62){scrollBy(0,h.top-n-4);return q.textContent}}})()"); g.wait_for_timeout(4200)
            r = g.evaluate("t=>{let h=5381;for(const c of t.toLowerCase().replace(/\\s+/g,' ').trim())h=(h*33^c.codePointAt(0))>>>0;return [!!(JSON.parse(localStorage.majlis_seen||'{}')[h.toString(36)]),[...document.querySelectorAll('.it')].some(e=>{const q=e.querySelector('h3,.short'),b=q.getBoundingClientRect();return q.textContent===t&&b.bottom<=innerHeight&&b.bottom>document.getElementById('now').getBoundingClientRect().top})]}", hid)
            chk(f'{engine}: a headline hidden behind the player does not count as read', r == [False, True], (r, hid)); g.context.close()
        g = page(scheme='dark')
        if PICS: g.screenshot(path=f'{PICS}/{engine}-dark.png')
        g.context.close()
        g = page(360, 640); g.evaluate("document.querySelectorAll('.secs button').length"); 
        for _ in range(12):
            if g.locator('.night.full').count(): break
            q = g.locator('.secs button:not(.done)')
            if g.locator('.secs').count(): q.first.tap()
            g.wait_for_timeout(150); m = g.locator('.end .big').first
            if m.count(): m.tap()
            g.wait_for_timeout(450)
            while g.locator('.night.fin').count() and g.locator('.night.fin .big').count(): g.locator('.night.fin .big').tap(); g.wait_for_timeout(150); g.locator('.end .big').first.tap(); g.wait_for_timeout(450)
        chk(f'{engine}: everything read: he can still listen', g.locator('.night.full .hear').count() == 1 and wide(g), g.locator('#app').inner_text()[:200])
        if PICS: g.screenshot(path=f'{PICS}/{engine}-done.png')
        chk(f'{engine}: no errors after reading all', not g.errs, g.errs); g.context.close(); b.close()
print(f'{ok} ok, {bad} failed'); sys.exit(bad > 0)
