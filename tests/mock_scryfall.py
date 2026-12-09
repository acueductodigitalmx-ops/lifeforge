"""Stand-in for api.scryfall.com and cards.scryfall.io used by the Playwright tests.
Responses follow the shapes documented at https://scryfall.com/docs/api (list objects,
card objects, card_faces for double-faced cards, image_uris, prints_search_uri, 404 for no matches).
Card names are real commanders so search behaviour is realistic; set names, artists and
images are placeholders generated here."""
import io, json, hashlib, urllib.parse
from PIL import Image, ImageDraw

IMG = 'https://cards.scryfall.io'

def uris(cid, face=''):
    k = f'{cid}{face}'
    return {s: f'{IMG}/{s}/front/{k[0]}/{k[1]}/{k}.jpg' for s in ('small', 'normal', 'large', 'art_crop', 'border_crop')}

def card(cid, oid, name, type_line, ci, kw=(), oracle='', set_='tst', set_name='Test Set', cn='1', year='2020', artist='Artist One', faces=None):
    c = {'object': 'card', 'id': cid, 'oracle_id': oid, 'name': name, 'type_line': type_line,
         'color_identity': list(ci), 'keywords': list(kw), 'set': set_, 'set_name': set_name,
         'collector_number': cn, 'released_at': f'{year}-01-01', 'scryfall_uri': f'https://scryfall.com/card/{set_}/{cn}',
         'prints_search_uri': f'https://api.scryfall.com/cards/search?order=released&q=oracleid%3A{oid}&unique=prints'}
    if faces:
        c['layout'] = 'modal_dfc'
        c['card_faces'] = [{'object': 'card_face', 'name': f[0], 'type_line': f[1], 'oracle_text': f[2], 'artist': f[3], 'image_uris': uris(cid, str(k))} for k, f in enumerate(faces)]
    else:
        c['layout'] = 'normal'; c['oracle_text'] = oracle; c['artist'] = artist; c['image_uris'] = uris(cid)
    return c

ATRAXA = [card(f'a{n}', 'oatraxa', "Atraxa, Praetors' Voice", 'Legendary Creature — Phyrexian Angel Horror', 'WUBG',
               ['Flying', 'Vigilance', 'Deathtouch', 'Lifelink', 'Proliferate'], 'Flying, vigilance, deathtouch, lifelink',
               set_=s, set_name=sn, cn=str(n), year=y, artist=a)
          for n, s, sn, y, a in [(1, 'c16', 'Commander 2016', '2016', 'Artist One'), (2, '2xm', 'Double Masters', '2020', 'Artist Two'), (3, 'one', 'Phyrexia Showcase', '2023', 'Artist Three')]]
ATRAXA[2]['full_art'] = True; ATRAXA[2]['frame_effects'] = ['showcase']
KRAUM = card('k1', 'okraum', 'Kraum, Ludevic\'s Opus', 'Legendary Creature — Zombie Horror', 'UR', ['Flying', 'Haste', 'Partner'], 'Partner', artist='Artist Four')
TYMNA = card('t1', 'otymna', 'Tymna the Weaver', 'Legendary Creature — Human Cleric', 'WB', ['Lifelink', 'Partner'], 'Partner', artist='Artist Five')
WILSON = card('w1', 'owilson', 'Wilson, Refined Grizzly', 'Legendary Creature — Bear Warrior', 'G', ['Reach', 'Trample', 'Ward', 'Choose a Background'], 'Choose a Background', artist='Artist Six')
GIANTS = card('g1', 'ogiants', 'Raised by Giants', 'Legendary Enchantment — Background', 'G', [], 'Commander creatures you own have base power and toughness 10/10.', artist='Artist Seven')
ESIKA = card('e1', 'oesika', 'Esika, God of the Tree // The Prismatic Bridge', 'Legendary Creature — God // Legendary Enchantment', 'WUBRG', [], '',
             faces=[('Esika, God of the Tree', 'Legendary Creature — God', 'Vigilance', 'Artist Eight'), ('The Prismatic Bridge', 'Legendary Enchantment', 'At the beginning of your upkeep...', 'Artist Nine')])
KRENKO = card('kr1', 'okrenko', 'Krenko, Mob Boss', 'Legendary Creature — Goblin Warrior', 'R', [], '{T}: Create X 1/1 red Goblin creature tokens.', artist='Artist Ten')
THRASIOS = card('th1', 'othrasios', 'Thrasios, Triton Hero', 'Legendary Creature — Merfolk Wizard', 'GU', ['Partner'], 'Partner', artist='Artist Eleven')
PIR = card('p1', 'opir', 'Pir, Imaginative Rascal', 'Legendary Creature — Human', 'G', ['Partner with'], 'Partner with Toothy, Imaginary Friend (When this creature enters, target player may put Toothy into their hand from their library, then shuffle.)', artist='Artist Twelve')
TOOTHY = card('to1', 'otoothy', 'Toothy, Imaginary Friend', 'Legendary Creature — Illusion', 'U', ['Partner with'], 'Partner with Pir, Imaginative Rascal (When this creature enters, ...)', artist='Artist Thirteen')
COMMANDERS = ATRAXA[:1] + [KRAUM, TYMNA, WILSON, ESIKA, KRENKO, THRASIOS, PIR, TOOTHY]
PRINTS = {'okrenko': [KRENKO], 'othrasios': [THRASIOS], 'opir': [PIR], 'otoothy': [TOOTHY], 'oatraxa': ATRAXA, 'okraum': [KRAUM], 'otymna': [TYMNA], 'owilson': [WILSON], 'ogiants': [GIANTS], 'oesika': [ESIKA]}

def lst(data):
    return {'object': 'list', 'total_cards': len(data), 'has_more': False, 'data': data}

class Mock:
    def __init__(self):
        self.mode = 'ok'          # ok | 500 | 429 | img404
        self.delay = {}           # substring of q -> seconds
        self.api_log = []         # (url, accept header)
        self.img_log = []
        self.aborted = []

    def search(self, q):
        ql = q.lower()
        if '!"' in ql:
            exact = ql.split('!"')[1].split('"')[0]
            hits = [c for c in COMMANDERS if c['name'].lower() == exact]
            return lst(hits) if hits else None
        if 'oracleid:' in ql:
            return lst(PRINTS.get(ql.split('oracleid:')[1].split()[0], []))
        name = ql
        for f in ('(is:commander or t:background)', 'is:commander', 't:background', 'keyword:partner', 'keyword:"friends forever"'):
            name = name.replace(f, ' ')
        name = name.strip()
        pool = COMMANDERS + [GIANTS] if 'or t:background' in ql else [GIANTS] if 't:background' in ql else [c for c in COMMANDERS if 'Partner' in c['keywords']] if 'keyword:partner' in ql else COMMANDERS + ([GIANTS] if 'or t:background' in ql else [])
        hits = [c for c in pool if all(w in c['name'].lower() for w in name.split())]
        return lst(hits) if hits else None

    def image(self, url):
        h = hashlib.md5(url.encode()).digest()
        w, hgt = (626, 457) if '/art_crop/' in url else (488, 680) if '/normal/' in url else (146, 204)
        im = Image.new('RGB', (w, hgt), (h[0], h[1], h[2]))
        d = ImageDraw.Draw(im)
        for k in range(0, w, 24):
            d.line([(k, 0), (k + hgt // 2, hgt)], fill=(255 - h[0], 255 - h[1], 200), width=6)
        d.ellipse([w // 2 - 70, hgt // 2 - 70, w // 2 + 70, hgt // 2 + 70], fill=(250, 250, 250))
        b = io.BytesIO(); im.save(b, 'JPEG', quality=80); return b.getvalue()

    async def handle(self, route):
        import asyncio
        req = route.request
        url = req.url
        if self.mode == 'offline' and 'scryfall' in url:
            return await route.abort('internetdisconnected')
        if url.startswith('https://api.scryfall.com/'):
            self.api_log.append((url, req.headers.get('accept', '')))
            q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get('q', [''])[0]
            for k, s in self.delay.items():
                if k in q:
                    await asyncio.sleep(s)
            cors = {'Access-Control-Allow-Origin': '*'}
            if self.mode == '500':
                return await route.fulfill(status=500, headers=cors, content_type='application/json', body=json.dumps({'object': 'error', 'status': 500}))
            if self.mode == '429':
                return await route.fulfill(status=429, headers=cors, content_type='application/json', body=json.dumps({'object': 'error', 'status': 429}))
            res = self.search(q)
            if res is None:
                return await route.fulfill(status=404, headers=cors, content_type='application/json', body=json.dumps({'object': 'error', 'code': 'not_found', 'status': 404}))
            return await route.fulfill(status=200, headers=cors, content_type='application/json', body=json.dumps(res))
        if '.scryfall.io/' in url:
            self.img_log.append(url)
            if self.mode == 'img404':
                return await route.fulfill(status=404, headers={'Access-Control-Allow-Origin': '*'}, body='')
            return await route.fulfill(status=200, headers={'Access-Control-Allow-Origin': '*', 'Content-Type': 'image/jpeg'}, body=self.image(url))
        if 'fonts.googleapis.com' in url or 'fonts.gstatic.com' in url:
            return await route.fulfill(status=200, content_type='text/css', body='')
        return await route.continue_()
