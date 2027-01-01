"""Builds the Noor Al-Quran website (static, Arabic) into docs/ (GitHub Pages serves docs/).

    python -X utf8 tools/build.py

Reads the app's own knowledge base (apps/nabdquran/tool/kg/build/noor_kg.sqlite in the studio
monorepo): verses, four tafsirs, sahih hadith (tier A: Bukhari + Muslim), topics, and the graph
edges between them. Every Quran verse, tafsir passage and hadith is copied exactly as stored, and
check() proves it before the build finishes. Nothing is rewritten.
"""
import html
import json
import os
import re
import shutil
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs'
APP = Path(r'C:\Users\PC\Documents\GitHub\IdealIntelligenceMobileApps\apps\nabdquran')
DB = APP / 'tool' / 'kg' / 'build' / 'noor_kg.sqlite'
PAGES_JSON = APP / 'assets' / 'quran' / 'quran_pages.json'
ICON = APP / 'assets' / 'images' / 'app_icon.png'
sys.path.insert(0, str(APP / 'tool' / 'kg'))
from kgtext import fold  # noqa: E402  the app's own folding, so the web search matches the app

BASE = os.environ.get('NOOR_BASE', 'https://noor.idealailabs.com/')
GA_SNIPPET = Path(r'C:\Users\PC\Documents\GitHub\IdealIntelligenceMobileApps\ops\growth\web-analytics\ga-snippet.html')
GA_TAG = GA_SNIPPET.read_text(encoding='utf-8').replace('\r\n', '\n').rstrip('\n')  # Google Analytics, once per page, right after the charset
GSC_TAG = os.environ.get('NOOR_GSC', 'Y-gsYqESch3gqy-c6D6JP-3armjiHIMPgX2_01axOE8')  # Search Console ownership tag; keep it
PLAY = 'https://play.google.com/store/apps/details?id=com.idealai.nabdquran&referrer=utm_source%3Dnoor-web%26utm_medium%3Dweb%26utm_campaign%3D'
APPLE = 'https://apps.apple.com/app/id6797600362'
E = html.escape
MIN_TEXTS = 5
MAX_VERSES, MAX_HADITH = 40, 25

# Topics we do not publish as stand-alone pages: texts on war, penalties, apostasy, rulers,
# other faiths and sects read out of context too easily on a public page. They stay in the app.
EXCLUDE = {
    'الكفر', 'الجهاد', 'فضل الجهاد', 'آداب الجهاد', 'أقسام الجهاد', 'الشهادة في سبيل الله', 'الحروب والغزوات',
    'اليهود', 'النصارى', 'أهل الذمة', 'الردة', 'حد الردة', 'الولاء والبراء', 'الطاغوت', 'القتل', 'القصاص',
    'الخروج على الإمام', 'شروط الإمامة العظمى', 'السياسة الشرعية', 'طاعة ولي الأمر', 'حق الإمام على الرعية',
    'الرقيق', 'العتق', 'الاعتقاد في آل البيت', 'أقسام الحديث المردود', 'تفسير الآيات', 'حد الزنا', 'حد السرقة',
    'حد الخمر', 'حد القذف', 'الحدود', 'الجنايات', 'الديات', 'النساء', 'الفتنة بين المسلمين', 'دم المسلم',
    'الأعمال الصالحة عن الميت وإهداء الثواب له', 'التشبه', 'الغيرة', 'اللعان',
}

# Page names in the words people search (Keyword Planner 2026-12-08, apps/nabdquran/docs/aso/2026-12-08-topic-keywords.md).
SEARCHED_NAME = {'فضل العلم': 'العلم وفضله', 'رزق الله': 'الرزق', 'حجاب المرأة المسلمة': 'الحجاب'}

# Hand-picked collections for searches that have no single topic. Every reference is checked to exist.
COLLECTIONS = [
    {'slug': 'al-umm', 'name': 'الأم', 'h1': 'آيات وأحاديث عن الأم',
     'title': 'آيات عن الأم وأحاديث صحيحة في بر الأم | نور القرآن',
     'desc': 'آيات قرآنية عن الأم والوصية بها، وأحاديث صحيحة من البخاري ومسلم في بر الأم، مع التفسير الميسر لكل آية. نصوص كما هي، بلا إعلانات.',
     'lead': 'ما جاء في القرآن الكريم عن الأم والوصية بها، ومن ذكرهن القرآن من الأمهات، ثم أحاديث صحيحة في برها.',
     'sections': [('الوصية بالأم والوالدين', ['31:14', '31:15', '46:15', '17:23', '17:24', '29:8', '2:233'], [], []),
                  ('أمهات في القرآن الكريم', ['28:7', '28:10', '28:13', '19:32'], [], []),
                  ('أحاديث صحيحة في بر الأم', [], ['h:bukhari:5971', 'h:muslim:2548a', 'h:bukhari:5975', 'h:bukhari:2620', 'h:muslim:1003a'], [])],
     'related': ['c:birr-al-walidayn', 'c:usrah']},
    {'slug': 'at-tasamuh', 'name': 'التسامح', 'h1': 'آيات وأحاديث عن التسامح والعفو عن الناس',
     'title': 'آيات عن التسامح والعفو عن الناس وأحاديث صحيحة | نور القرآن',
     'desc': 'آيات قرآنية عن التسامح والعفو والصفح عن الناس وكظم الغيظ، وأحاديث صحيحة من البخاري ومسلم، مع التفسير الميسر. بلا إعلانات.',
     'lead': 'ما جاء في القرآن الكريم في العفو عن الناس والصفح وكظم الغيظ ومقابلة الإساءة بالإحسان، ثم أحاديث صحيحة في ذلك.',
     'sections': [('العفو والصفح عن الناس', ['3:134', '24:22', '42:40', '42:43', '42:37', '64:14', '2:237', '15:85', '7:199', '23:96', '41:34', '16:126'], [], []),
                  ('أحاديث صحيحة في العفو وكظم الغيظ', [], ['h:muslim:2588', 'h:bukhari:6114', 'h:bukhari:6116', 'h:bukhari:6853', 'h:bukhari:3560'], [])],
     'related': ['c:kazm-al-ghayz', 'c:al-hilm', 'c:akhlaq-an-nabi']},
    {'slug': 'ramadan', 'name': 'رمضان', 'h1': 'آيات وأحاديث عن رمضان',
     'title': 'آيات عن رمضان والصيام وليلة القدر وأحاديث صحيحة | نور القرآن',
     'desc': 'آيات الصيام ورمضان وليلة القدر، وأحاديث صحيحة من البخاري ومسلم في فضل الصيام والقيام والعشر الأواخر والاعتكاف وزكاة الفطر، مع التفسير الميسر.',
     'lead': 'آيات رمضان والصيام وليلة القدر، وأحاديث صحيحة في فضل الصيام وقيام رمضان والعشر الأواخر والاعتكاف والسحور وزكاة الفطر.',
     'sections': [('رمضان وفرض الصيام', ['2:183', '2:184', '2:185', '2:186', '2:187'], [], ['c:ramadan', 'c:al-siyam']),
                  ('فضل الصيام', [], [], ['c:fadl-al-siyam']),
                  ('ليلة القدر والعشر الأواخر', ['97:1', '97:2', '97:3', '97:4', '97:5', '44:3'], [], ['c:laylat-al-qadr', 'c:al-3ashr-al-awakhir', 'c:nuzul-al-quran-fi-ramadan']),
                  ('قيام رمضان والتراويح', [], [], ['c:salat-al-tarawih']),
                  ('الاعتكاف', [], [], ['c:al-i3tikaf']),
                  ('السحور والإفطار', [], [], ['c:al-suhur', 'c:al-iftar']),
                  ('زكاة الفطر', [], [], ['c:zakat-al-fitr'])],
     'related': ['c:al-siyam', 'c:laylat-al-qadr', 'c:qiyam-al-layl']},
]

# «آيات قرآنية» hub: the topics people search most, two verses each, linking to the full page.
AYAT_HUB = [('الصبر', 'c:al-sabr', ['2:153', '39:10']), ('الرزق', None, ['11:6', '65:3']), ('الصلاة', None, ['2:45', '29:45']),
            ('الموت', None, ['3:185', '62:8']), ('العلم', 'c:fadl-al-ilm', ['20:114', '58:11']), ('الظلم', None, ['14:42', '26:227']),
            ('بر الوالدين', 'c:birr-al-walidayn', ['17:23', '17:24']), ('الأم', 'al-umm', ['31:14', '46:15']),
            ('التسامح', 'at-tasamuh', ['24:22', '42:40']), ('الصدقة', None, ['2:261', '2:274']), ('الجنة', None, ['3:133', '18:107']),
            ('الدعاء', None, ['2:186', '40:60']), ('الاستغفار', None, ['71:10', '11:3']), ('الشكر', None, ['14:7', '2:152']),
            ('حسن الخلق', 'c:husn-al-khuluq', ['68:4', '3:159']), ('الحزن', None, ['9:40', '3:139']), ('الفرج', None, ['94:5', '94:6']),
            ('التوبة', None, ['39:53', '66:8']), ('التوكل', None, ['33:3', '14:12']), ('الحجاب', None, ['33:59', '24:31']),
            ('رمضان', 'ramadan', ['2:185', '97:1'])]

NAV = [('quran/', 'القرآن'), ('topics/', 'الموضوعات'), ('graph/', 'خريطة المعرفة'), ('words/', 'كلمات القرآن'),
       ('search/', 'البحث'), ('khatma/jadwal-khatmat-ramadan/', 'الختمة')]
WORD_POS = {'N', 'V', 'ADJ', 'PN', 'ADJ,N', 'N,T', 'LOC,N', 'N,PN'}


def n_ayat(n):
    return 'آية واحدة' if n == 1 else 'آيتان' if n == 2 else f'{n} آيات' if n <= 10 else f'{n} آية'


def n_hadith(n):
    return 'حديث واحد' if n == 1 else 'حديثان' if n == 2 else f'{n} أحاديث' if n <= 10 else f'{n} حديثًا'


def n_texts(n):
    return 'نص واحد' if n == 1 else 'نصان' if n == 2 else f'{n} نصوص' if n <= 10 else f'{n} نصًا'


def n_places(n):
    return 'موضع واحد' if n == 1 else 'موضعان' if n == 2 else f'{n} مواضع' if n <= 10 else f'{n} موضعًا'


# ---------------------------------------------------------------- page shell

def store_click(store, placement):
    """GA event on a store tap (APP_BANNER_RULES.md); the link still opens the store if GA is blocked."""
    return f'''onclick="window.gtag&amp;&amp;gtag('event','store_click',{{store:'{store}',placement:'{placement}'}})"'''


def app_bar(depth):
    """The slim app bar at the very top of every page, right after <body> (owner, 2026-12-13).
    Both stores are live (checked 2026-12-13: App Store id6797600362 and Play com.idealai.nabdquran answer 200)."""
    return (f'<aside class="appbar" aria-label="تطبيق نور القرآن"><img src="{depth}assets/noor-icon.png" alt="" width="24" height="24">'
            f'<span>حمّل التطبيق مجاناً</span><span class="appbar-st">'
            f'<a href="{E(PLAY + "top-bar")}" {store_click("android", "top_bar")}>Google Play</a>'
            f'<a href="{APPLE}" {store_click("ios", "top_bar")}>App Store</a></span></aside>')


def hero_cta():
    """On the home page the app is the first call to action in the hero."""
    return (f'<p class="row hero-app"><a class="btn" href="{E(PLAY + "home-hero")}" {store_click("android", "home_hero")}>حمّل نور القرآن من Google Play</a>'
            f'<a class="btn ghost" href="{APPLE}" {store_click("ios", "home_hero")}>App Store</a></p>')


def app_card(campaign, depth):
    return f'''<aside class="app" aria-label="تطبيق نور القرآن">
<img src="{depth}assets/noor-icon.png" alt="" width="56" height="56" loading="lazy">
<div><b>نور القرآن: ختمة جماعية</b><p>مصحف يعمل بلا إنترنت، وتلاوة، وبحث في القرآن والسنة بالموضوع، وختمة جماعية تدعو لها أهلك عبر واتساب. بلا إعلانات.</p>
<div class="row"><a class="btn" href="{E(PLAY + campaign)}">Google Play</a><a class="btn ghost" href="{APPLE}">App Store</a></div></div>
</aside>'''


def page(path, title, desc, body, campaign, ld=None, extra_head='', extra_foot='', wide=False):
    """path like 'quran/2/255/'; '' is the home page."""
    depth = '../' * path.count('/')
    url = BASE + path
    nav = ''.join(f'<a href="{depth}{p}"{" aria-current=page" if path.startswith(p.split("/")[0] + "/") and p else ""}>{t}</a>' for p, t in NAV)
    lds = ld if isinstance(ld, list) else [ld] if ld else []
    ldj = ''.join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False).replace('<', '\\u003c') + '</script>' for x in lds)
    gsc = f'<meta name="google-site-verification" content="{E(GSC_TAG)}">' if GSC_TAG and path == '' else ''
    doc = f'''<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
{GA_TAG}
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{url}">{gsc}
<meta property="og:type" content="website"><meta property="og:site_name" content="نور القرآن">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}">
<meta property="og:url" content="{url}"><meta property="og:image" content="{BASE}assets/noor-icon.png"><meta property="og:locale" content="ar_AR">
<meta name="theme-color" content="#0f3d2a">
<link rel="icon" href="{depth}assets/noor-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Amiri+Quran&family=Amiri:wght@400;700&family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&display=swap">
<link rel="stylesheet" href="{depth}assets/site.css">
{extra_head}{ldj}
</head>
<body data-root="{depth}">
{app_bar(depth)}
<header class="top"><div class="bar">
<a class="brand" href="{depth}"><img src="{depth}assets/noor-icon.png" alt="" width="30" height="30">نور القرآن</a>
<form class="hsearch noprint" action="{depth}search/" method="get" role="search"><input type="search" name="q" placeholder="ابحث في القرآن والسنة" aria-label="بحث"></form>
</div><nav aria-label="الأقسام">{nav}</nav></header>
<main{' class="wide"' if wide else ''}>
{body}
{app_card(campaign, depth)}
</main>
<footer><div>
<p><b>المصادر.</b> نص القرآن الكريم برواية حفص بالرسم العثماني كما في التطبيق (Quran.com). التفسير الميسر (مجمع الملك فهد) والمختصر في التفسير (مركز تفسير) عن <a href="https://quranenc.com/">QuranEnc.com</a> دون تعديل. تفسير ابن كثير وتفسير الجلالين نصوص تراثية في الملك العام. الأحاديث من صحيحي البخاري ومسلم كما هي، وأرقامها توافق <a href="https://sunnah.com/">sunnah.com</a>. كلمات القرآن من <a href="http://corpus.quran.com">Quranic Arabic Corpus</a> على نص <a href="http://tanzil.info">Tanzil</a>، وبيانات الأجزاء من Tanzil.net.</p>
<p>ربط النصوص بالموضوعات تم بمساعدة الحاسوب ثم روجع، وهو للقراءة والتدبر وليس فتوى. لا إعلانات ولا تسجيل. نعدّ الزيارات بأداة Google Analytics (التفاصيل في صفحة الخصوصية).</p>
<p><a href="{depth}privacy.html">الخصوصية</a> · <a href="{depth}support.html">الدعم</a> · <a href="{depth}ayat-quraniya/">آيات قرآنية</a> · © 2026 Ideal AI</p>
</div></footer>
<script src="{depth}assets/site.js" defer></script>{extra_foot}
</body>
</html>
'''
    out = OUT / path / 'index.html'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding='utf-8', newline='\n')
    return url


def crumbs(trail, depth):
    """trail: [(name, path or None)] from the home page down."""
    h = '<p class="crumbs">' + ' › '.join(f'<a href="{depth}{p}">{E(n)}</a>' if p is not None else E(n) for n, p in trail) + '</p>'
    ld = {'@context': 'https://schema.org', '@type': 'BreadcrumbList',
          'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': BASE + (p or '')} for i, (n, p) in enumerate(trail)]}
    return h, ld


def mini_graph(center, nodes, depth, gq=''):
    """A small map that reads well on a phone: the center node on top, up to 12 linked nodes in two
    columns under it. nodes: [(label, kind, path)], kind: topic | verse | hadith | word. Plain SVG with links."""
    nodes = nodes[:12]
    if not nodes:
        return ''
    W, cx, top, row = 440, 220, 96, 50
    rows = (len(nodes) + 1) // 2
    H = top + rows * row - 8
    out = [f'<figure class="mgraph"><svg viewBox="0 0 {W} {H}" role="img" aria-label="خريطة الروابط: {E(center[0])}">']
    pts = []
    for i in range(len(nodes)):
        col, r = i % 2, i // 2
        x = 330 if col == 0 else 110
        if len(nodes) % 2 and i == len(nodes) - 1:
            x = cx
        pts.append((x, top + r * row))
    for (x, y) in pts:
        out.append(f'<path d="M{cx} 50 C{cx} {y - 30} {x} {y - 40} {x} {y - 17}"/>')
    for (lab, kind, p), (x, y) in zip(nodes, pts):
        short = lab if len(lab) <= 20 else lab[:19] + '…'
        w = max(80, min(204, 9 * len(short) + 30))
        out.append(f'<a href="{depth}{p}"><g class="n n-{kind}"><rect x="{x - w / 2:.0f}" y="{y - 17}" width="{w}" height="34" rx="17"/>'
                   f'<text x="{x}" y="{y + 5}">{E(short)}</text><title>{E(lab)}</title></g></a>')
    cl = center[0] if len(center[0]) <= 24 else center[0][:23] + '…'
    cw = max(120, min(300, 10 * len(cl) + 44))
    out.append(f'<g class="n c"><rect x="{cx - cw / 2:.0f}" y="6" width="{cw:.0f}" height="44" rx="22"/><text x="{cx}" y="34">{E(cl)}</text></g>')
    out.append('</svg><figcaption><span class="k k-topic">موضوع</span><span class="k k-verse">آية أو سورة</span><span class="k k-hadith">حديث</span><span class="k k-word">كلمة</span>'
               f' · <a href="{depth}graph/{gq}">{"افتحه في خريطة المعرفة" if gq else "خريطة المعرفة كاملة"}</a></figcaption></figure>')
    return ''.join(out)


# ---------------------------------------------------------------- data

def merge_chunks(chunks):
    """Ibn Kathir is stored as overlapping ~2,000-character pieces. Join them back into the exact passage."""
    text = chunks[0]
    for c in chunks[1:]:
        k = 0
        for n in range(min(len(text), len(c), 600), 20, -1):
            if text.endswith(c[:n]):
                k = n
                break
        text += c[k:]
    for c in chunks:
        assert c in text
    return text


def bw_slug(bw):
    m = {'$': 'sh', '>': 'a', '<': 'i', '|': 'aa', '{': 'a', '*': 'dh', 'S': 's', 'D': 'd', 'T': 't', 'Z': 'z', 'H': 'h',
         'E': '3', 'g': 'gh', 'x': 'kh', 'v': 'th', 'Y': 'a', 'p': 'h', 'A': 'a', "'": '2', '&': '2', '}': '2', 'j': 'j'}
    s = ''.join(m.get(ch, ch if ch.isalnum() and ch.isascii() else '') for ch in bw)
    s = re.sub(r'[aiuoFNK~`^#@_]+', lambda mm: mm.group(0)[0] if mm.group(0)[0] in 'aiu' else '', s)
    return s.lower().strip('-') or 'w'


def hadith_order(hid):
    m = re.match(r'h:(\w+):(\d+)(\w*)', hid)
    return ({'bukhari': 0, 'muslim': 1}.get(m.group(1), 2), int(m.group(2)), m.group(3)) if m else (9, 0, '')


class KB:
    def __init__(self):
        c = sqlite3.connect(DB)
        c.row_factory = sqlite3.Row
        self.verses = {}
        for r in c.execute("select id,surah,ayah,text_ar,text_fold,juz,page,revelation_place,revelation_order,meta from items where kind='verse'"):
            m = json.loads(r['meta'])
            self.verses[r['id']] = {'id': r['id'], 's': int(r['surah']), 'a': int(r['ayah']), 'text': r['text_ar'], 'fold': r['text_fold'],
                                    'sname': m['surah_name_ar'], 'sname_en': m.get('surah_name_en', ''), 'imlaei': m.get('imlaei', ''),
                                    'juz': int(r['juz']), 'page': int(r['page']), 'place': r['revelation_place'], 'order': r['revelation_order']}
        self.vorder = sorted(self.verses, key=lambda k: (self.verses[k]['s'], self.verses[k]['a']))
        self.surahs = {}
        for vid in self.vorder:
            v = self.verses[vid]
            s = self.surahs.setdefault(v['s'], {'n': v['s'], 'name': v['sname'], 'en': v['sname_en'], 'ayat': 0, 'place': v['place'],
                                                'order': v['order'], 'page': v['page'], 'juz': v['juz']})
            s['ayat'] += 1
        # Tafsir.
        self.muy, self.mukh, self.jal = {}, {}, {}
        for r in c.execute("select source,surah,ayah_from,ayah_to,text_ar from items where source in ('muyassar','mukhtasar','jalalayn')"):
            d = {'muyassar': self.muy, 'mukhtasar': self.mukh, 'jalalayn': self.jal}[r['source']]
            d[(int(r['surah']), int(r['ayah_from']))] = (int(r['ayah_to'] or r['ayah_from']), r['text_ar'])
        ik = defaultdict(list)
        for r in c.execute("select id,surah,ayah_from,ayah_to,text_ar from items where source='ibnkathir'"):
            n = int(r['id'].rsplit(':', 1)[1])
            ik[(int(r['surah']), int(r['ayah_from']))].append((n, int(r['ayah_to'] or r['ayah_from']), r['text_ar']))
        self.ik, self.ik_cover = {}, {}
        for k, parts in ik.items():
            parts.sort()
            self.ik[k] = (max(p[1] for p in parts), merge_chunks([p[2] for p in parts]), [p[2] for p in parts])
            for a in range(k[1], self.ik[k][0] + 1):
                self.ik_cover.setdefault((k[0], a), k)
        # Hadith (tier A only).
        self.hadith = {}
        for r in c.execute("select id,ref,url,text_ar,matn_ar,collection from items where kind='hadith' and tier='A'"):
            self.hadith[r['id']] = dict(r)
        # Topics and their accepted links to verses and tier-A hadith.
        self.topics = {r['id']: dict(r) for r in c.execute("select id,label_ar,parent_id,aliases from entities where type='topic'")}
        self.links, self.text_topics = defaultdict(set), defaultdict(set)
        for r in c.execute("select src,dst from edges where type='mentions' and review='accept'"):
            if r['src'] in self.verses or r['src'] in self.hadith:
                self.links[r['dst']].add(r['src'])
                self.text_topics[r['src']].add(r['dst'])
        # Verse <-> verse (Ibn Kathir cross references), hadith -> verse.
        self.related = defaultdict(Counter)
        for r in c.execute("select src,dst from edges where type='related_verse' and review='accept'"):
            if r['src'] != r['dst']:
                self.related[r['src']][r['dst']] += 1
                self.related[r['dst']][r['src']] += 1
        self.quotes = defaultdict(set)
        for r in c.execute("select src,dst from edges where type='quotes_verse' and review='accept'"):
            if r['src'] in self.hadith:
                self.quotes[r['dst']].add(r['src'])
        # Words (lemmas) and roots, from the Quranic Arabic Corpus.
        self.lemmas = {}
        for r in c.execute("select id,label_ar,aliases,props from entities where type='lemma'"):
            p = json.loads(r['props'] or '{}')
            self.lemmas[r['id']] = {'id': r['id'], 'label': r['label_ar'], 'forms': json.loads(r['aliases'] or '[]'), 'pos': ','.join(p.get('pos', [])),
                                    'bw': p.get('buckwalter', ''), 'root': p.get('root'), 'fold': p.get('fold', '')}
        self.roots = {r['id']: r['label_ar'] for r in c.execute("select id,label_ar from entities where type='root'")}
        self.verse_lemmas, self.lemma_verses = defaultdict(list), defaultdict(list)
        for r in c.execute("select src,dst from edges where type='has_lemma' and review='accept'"):
            if r['src'] in self.verses and r['dst'] in self.lemmas:
                self.verse_lemmas[r['src']].append(r['dst'])
                self.lemma_verses[r['dst']].append(r['src'])
        self.juz_start = [r[1] for r in c.execute("select cast(juz as int) j, min(cast(page as int)) from items where kind='verse' group by j order by j")]

    def v(self, key):
        return self.verses['q:' + key]


# ---------------------------------------------------------------- site model (names, slugs, what is published)

class Site:
    def __init__(self, kb):
        self.kb = kb
        t = kb.topics

        def ancestors(tid):
            out, seen = [], set()
            p = t[tid]['parent_id']
            while p and p in t and p not in seen:
                seen.add(p); out.append(p); p = t[p]['parent_id']
            return out
        self.ancestors = ancestors
        self.excluded = lambda tid: any(t[x]['label_ar'] in EXCLUDE for x in [tid] + ancestors(tid))
        coll = {c['slug'] for c in COLLECTIONS}
        self.published = {x for x, s in kb.links.items() if x in t and len(s) >= MIN_TEXTS and not self.excluded(x) and x.split(':', 1)[1] not in coll}
        self.slug = {x: x.split(':', 1)[1] for x in t}
        self.asma = {x for x in t if 'c:asma-wa-sifat' in ancestors(x)}
        self.children = defaultdict(list)
        for x, d in t.items():
            if d['parent_id']:
                self.children[d['parent_id']].append(x)
        # Words with a page: content words found in at least two verses.
        used = {}
        self.word_slug = {}
        for lid, L in kb.lemmas.items():
            if L['pos'] in WORD_POS and len(kb.lemma_verses[lid]) >= 2:
                s = bw_slug(L['bw'])
                base, i = s, 2
                while s in used:
                    s = f'{base}-{i}'; i += 1
                used[s] = lid
                self.word_slug[lid] = s

    def name(self, x):
        lab = self.kb.topics[x]['label_ar']
        if lab in SEARCHED_NAME:
            return SEARCHED_NAME[lab]
        if x in self.asma and lab.startswith('ال') and ' ' not in lab and lab != 'الله':
            return f'اسم الله {lab}'
        return lab

    def tpath(self, x):
        return f'topics/{self.slug[x]}/'

    @staticmethod
    def vpath(v):
        return f"quran/{v['s']}/{v['a']}/"

    def vlabel(self, v):
        return f"{v['sname']} {v['a']}"


# ---------------------------------------------------------------- shared blocks

def verse_card(site, v, depth, chips=True, tafsir=True, exclude_topic=None):
    kb = site.kb
    tf = kb.muy.get((v['s'], v['a']))
    ch = ''
    if chips:
        others = sorted((o for o in kb.text_topics[v['id']] if o != exclude_topic and o in site.published), key=lambda o: -len(kb.links[o]))
        if others:
            ch = '<ul class="chips">' + ''.join(f'<li><a href="{depth}{site.tpath(o)}">{E(site.name(o))}</a></li>' for o in others[:4]) + '</ul>'
    return (f'<li class="card"><p class="q">{E(v["text"])}</p>'
            f'<div class="ref"><b><a href="{depth}{site.vpath(v)}">{E(site.vlabel(v))}</a></b><a href="{depth}{site.vpath(v)}">التفسير والروابط</a></div>'
            + (f'<details><summary>التفسير الميسر</summary><p class="t">{E(tf[1])}</p></details>' if tafsir and tf else '') + ch + '</li>')


def hadith_card(site, h, depth, chips=True, exclude_topic=None):
    kb = site.kb
    ch = ''
    if chips:
        others = sorted((o for o in kb.text_topics[h['id']] if o != exclude_topic and o in site.published), key=lambda o: -len(kb.links[o]))
        if others:
            ch = '<ul class="chips">' + ''.join(f'<li><a href="{depth}{site.tpath(o)}">{E(site.name(o))}</a></li>' for o in others[:4]) + '</ul>'
    return (f'<li class="card"><p class="h">{E(h["matn_ar"] or h["text_ar"])}</p>'
            f'<div class="ref"><b>{E(h["ref"])}</b><a href="{E(h["url"])}" rel="noopener">الحديث بإسناده</a></div>{ch}</li>')


# ---------------------------------------------------------------- topics

def build_topics(site):
    kb = site.kb
    urls, index = [], []
    for t in sorted(site.published, key=lambda x: -len(kb.links[x])):
        texts = kb.links[t]
        vs = sorted((kb.verses[x] for x in texts if x in kb.verses), key=lambda v: (v['s'], v['a']))
        hs = sorted((kb.hadith[x] for x in texts if x in kb.hadith), key=lambda h: hadith_order(h['id']))
        nm = site.name(t)
        h1 = f'آيات وأحاديث عن {nm}' if vs and hs else f'آيات عن {nm}' if vs else f'أحاديث عن {nm}'
        parts = ([n_ayat(len(vs))] if vs else []) + ([n_hadith(len(hs)) + ' من الصحيحين'] if hs else [])
        desc = (f'{" و".join(parts)} عن {nm}، ' + ('مع التفسير الميسر لكل آية، ' if vs else '') + 'وموضوعات قريبة منه. نصوص كما هي، بلا إعلانات.')
        depth = '../../'
        anc = [a for a in reversed(site.ancestors(t)) if a in site.published]
        ch, cld = crumbs([('الرئيسية', ''), ('الموضوعات', 'topics/')] + [(site.name(a), site.tpath(a)) for a in anc] + [(nm, None)], depth)
        # Related topics: parent, sub-topics, then topics sharing the most texts, then siblings.
        rel = []
        par = kb.topics[t]['parent_id']
        if par in site.published:
            rel.append((par, 'الموضوع الأعم'))
        for c in sorted((x for x in site.children[t] if x in site.published), key=lambda x: -len(kb.links[x])):
            rel.append((c, 'موضوع فرعي'))
        shared = Counter(o for x in texts for o in kb.text_topics[x] if o != t and o in site.published)
        for o, n in shared.most_common(30):
            if n >= 2 and all(o != r[0] for r in rel):
                rel.append((o, f'يشترك معه في {n_texts(n)}'))
        sib = [x for x in site.children.get(par, []) if x != t and x in site.published and all(x != r[0] for r in rel)] if par else []
        for x in sorted(sib, key=lambda x: -len(kb.links[x])):
            rel.append((x, 'من الباب نفسه'))
        rel = rel[:12]
        body = [ch, f'<h1>{E(h1)}</h1>',
                f'<p class="lead">{E(" و".join(parts))} عن {E(nm)}، جمعناها من القرآن الكريم وصحيحي البخاري ومسلم، مع روابط إلى الموضوعات القريبة.</p>',
                mini_graph((nm, 'topic'), [(site.name(o), 'topic', site.tpath(o)) for o, _ in rel[:10]], depth, f'?t={site.slug[t]}'),
                '<p class="note">جمعنا هذه النصوص حسب الموضوع بمساعدة الحاسوب ثم راجعناها، فقد يفوتنا نص أو يأتي نص قريب من الموضوع لا عنه مباشرة. هي نصوص للقراءة والتدبر، وليست فتوى.</p>']
        if vs:
            body.append(f'<h2>{"آيات" if len(vs) > 2 else "من القرآن الكريم"} عن {E(nm)}</h2><ol class="list">'
                        + ''.join(verse_card(site, v, depth, exclude_topic=t) for v in vs[:MAX_VERSES]) + '</ol>')
            if len(vs) > MAX_VERSES:
                body.append(f'<p class="more">وفي التطبيق {n_ayat(len(vs))} كلها عن هذا الموضوع.</p>')
        if hs:
            body.append(f'<h2>أحاديث صحيحة عن {E(nm)}</h2><ol class="list">' + ''.join(hadith_card(site, h, depth, exclude_topic=t) for h in hs[:MAX_HADITH]) + '</ol>')
            if len(hs) > MAX_HADITH:
                body.append(f'<p class="more">وفي التطبيق {n_hadith(len(hs))} كلها عن هذا الموضوع.</p>')
        if rel:
            body.append('<h2>موضوعات ذات صلة</h2><ul class="rel">' + ''.join(
                f'<li><a href="{depth}{site.tpath(o)}"><b>{E(site.name(o))}</b><span>{n_texts(len(kb.links[o]))}</span><small>{E(why)}</small></a></li>' for o, why in rel) + '</ul>')
        body.append(f'<p class="more">ابحث عن كلمة في القرآن أو عن موضوع آخر: <a href="{depth}search/?q={E(nm)}">باحث قرآني</a></p>')
        ld = [cld, {'@context': 'https://schema.org', '@type': 'WebPage', 'name': h1, 'inLanguage': 'ar', 'url': BASE + site.tpath(t),
                    'about': {'@type': 'Thing', 'name': nm}, 'isPartOf': {'@type': 'WebSite', 'name': 'نور القرآن', 'url': BASE}}]
        urls.append(page(site.tpath(t), f'{h1} | نور القرآن', desc, '\n'.join(body), 'topic-' + site.slug[t], ld))
        index.append((t, nm, len(vs), len(hs)))
    return urls, index


def build_collections(site):
    kb = site.kb
    urls = []
    for c in COLLECTIONS:
        depth = '../../'
        seen, blocks, nv, nh = set(), [], 0, 0
        for title, vrefs, hids, tids in c['sections']:
            vs = [kb.v(r) for r in vrefs]
            hs = [kb.hadith[h] for h in hids]
            for tid in tids:
                assert tid in kb.topics, tid
                vs += sorted((kb.verses[x] for x in kb.links[tid] if x in kb.verses), key=lambda v: (v['s'], v['a']))
                hs += sorted((kb.hadith[x] for x in kb.links[tid] if x in kb.hadith), key=lambda h: hadith_order(h['id']))
            vs = [v for v in vs if not (v['id'] in seen or seen.add(v['id']))][:20]
            hs = [h for h in hs if not (h['id'] in seen or seen.add(h['id']))][:10]
            if not vs and not hs:
                continue
            nv += len(vs); nh += len(hs)
            blocks.append(f'<h2>{E(title)}</h2>' + (f'<ol class="list">{"".join(verse_card(site, v, depth) for v in vs)}</ol>' if vs else '')
                          + (f'<ol class="list">{"".join(hadith_card(site, h, depth) for h in hs)}</ol>' if hs else ''))
        rel = [x for x in c['related'] if x in site.published]
        ch, cld = crumbs([('الرئيسية', ''), ('الموضوعات', 'topics/'), (c['name'], None)], depth)
        body = [ch, f'<h1>{E(c["h1"])}</h1>', f'<p class="lead">{E(c["lead"])}</p>',
                mini_graph((c['name'], 'topic'), [(site.name(o), 'topic', site.tpath(o)) for o in rel], depth),
                '<p class="note">اخترنا هذه النصوص لهذه الصفحة، وكل نص منقول كما هو. هي نصوص للقراءة والتدبر، وليست فتوى.</p>'] + blocks
        if rel:
            body.append('<h2>موضوعات ذات صلة</h2><ul class="rel">' + ''.join(
                f'<li><a href="{depth}{site.tpath(o)}"><b>{E(site.name(o))}</b><span>{n_texts(len(kb.links[o]))}</span></a></li>' for o in rel) + '</ul>')
        ld = [cld, {'@context': 'https://schema.org', '@type': 'WebPage', 'name': c['h1'], 'inLanguage': 'ar', 'url': BASE + f'topics/{c["slug"]}/'}]
        urls.append(page(f'topics/{c["slug"]}/', c['title'], c['desc'], '\n'.join(body), 'coll-' + c['slug'], ld))
        c['count'] = nv + nh
    return urls


def build_topics_hub(site, index):
    kb = site.kb

    def top(t):
        a = site.ancestors(t)
        return a[-1] if a else t
    groups = defaultdict(list)
    for t, nm, nv, nh in index:
        groups[top(t)].append((t, nm, nv, nh))
    blocks = []
    for g, items in sorted(groups.items(), key=lambda kv: -sum(x[2] + x[3] for x in kv[1])):
        items.sort(key=lambda x: -(x[2] + x[3]))
        head = E(site.name(g)) if g not in site.published else f'<a href="{site.slug[g]}/">{E(site.name(g))}</a>'
        blocks.append(f'<section class="group"><h2>{head}</h2><ul class="chips">' + ''.join(
            f'<li><a href="{site.slug[t]}/">{E(nm)} <small>{nv + nh}</small></a></li>' for t, nm, nv, nh in items if t != g) + '</ul></section>')
    colls = ''.join(f'<li><a href="{c["slug"]}/"><b>{E(c["h1"])}</b><span>{n_texts(c["count"])}</span></a></li>' for c in COLLECTIONS)
    body = f'''<p class="crumbs"><a href="../">الرئيسية</a> › الموضوعات</p>
<h1>موضوعات القرآن والسنة</h1>
<p class="lead">{len(index)} موضوعًا، في كل موضوع آيات القرآن الكريم والأحاديث الصحيحة من البخاري ومسلم، مع التفسير الميسر وروابط إلى الموضوعات القريبة منه. هي الموضوعات نفسها التي يبحث فيها تطبيق نور القرآن. <a href="../graph/">شاهدها خريطةً مترابطة</a>.</p>
<h2>صفحات مختارة</h2><ul class="rel">{colls}<li><a href="../ayat-quraniya/"><b>آيات قرآنية حسب الموضوع</b><span>{len(AYAT_HUB)} موضوعًا</span></a></li></ul>
{''.join(blocks)}'''
    return page('topics/', 'موضوعات القرآن الكريم والسنة: آيات وأحاديث صحيحة حسب الموضوع | نور القرآن',
                f'{len(index)} موضوعًا من القرآن الكريم والسنة: آيات وأحاديث صحيحة من البخاري ومسلم لكل موضوع، مع التفسير الميسر. بلا إعلانات.',
                body, 'topics-hub')


def build_ayat_hub(site):
    kb = site.kb
    by_label = {}
    for x in site.published:
        by_label.setdefault(site.name(x), x)
    coll = {c['slug'] for c in COLLECTIONS}
    blocks = []
    for label, target, refs in AYAT_HUB:
        if target in coll:
            path = f'topics/{target}/'
        else:
            tid = target or by_label.get(label)
            path = site.tpath(tid) if tid in site.published else None
        vs = [kb.v(r) for r in refs]
        more = f'<p class="more"><a href="../{path}">كل الآيات والأحاديث عن {E(label)} ←</a></p>' if path else ''
        blocks.append(f'<section><h2 id="{E(label)}">آيات عن {E(label)}</h2><ol class="list">'
                      + ''.join(verse_card(site, v, '../', chips=False) for v in vs) + f'</ol>{more}</section>')
    toc = '<p class="row toc">' + ''.join(f'<a class="chip" href="#{E(l)}">{E(l)}</a>' for l, _, _ in AYAT_HUB) + '</p>'
    body = f'''<p class="crumbs"><a href="../">الرئيسية</a> › آيات قرآنية</p>
<h1>آيات قرآنية حسب الموضوع</h1>
<p class="lead">آيات قرآنية عن الصبر والرزق والدعاء والتوبة وبر الوالدين وغيرها من الموضوعات التي يبحث عنها الناس، آيتان لكل موضوع مع التفسير الميسر، ورابط إلى كل ما جاء فيه.</p>
{toc}{''.join(blocks)}'''
    return page('ayat-quraniya/', 'آيات قرآنية عن الصبر والرزق والدعاء والتوبة وغيرها، مع التفسير | نور القرآن',
                'آيات قرآنية قصيرة ومؤثرة حسب الموضوع: الصبر، الرزق، الدعاء، الاستغفار، التوبة، بر الوالدين، الأم، رمضان، مع التفسير الميسر لكل آية.',
                body, 'ayat-hub')


# ---------------------------------------------------------------- Quran: surah index, surah pages, verse pages

def verse_title_words(v, n=7):
    w = (v['imlaei'] or '').split()
    return ' '.join(w[:n]) + ('…' if len(w) > n else '')


def verse_title(v, limit=60):
    """Search title of a verse page, at most `limit` characters: the site name goes first, then words of the opening."""
    for n, brand in ((7, ' | نور القرآن'), (7, ''), (6, ''), (5, ''), (4, ''), (3, ''), (2, ''), (1, '')):
        title = f'﴿{verse_title_words(v, n)}﴾ {v["sname"]} {v["a"]} - التفسير{brand}'
        if len(title) <= limit:
            break
    return title


def clip(text, limit):
    """Meta description: cut at a word, with an ellipsis, when the text is longer than `limit`."""
    return text if len(text) <= limit else text[:limit].rsplit(' ', 1)[0].rstrip(' ،؛:-') + '…'


def build_quran(site):
    kb = site.kb
    urls = []
    # Index.
    cards = ''.join(f'<li><a href="{s}/"><span class="no">{s}</span><b>سورة {E(d["name"])}</b><small>{n_ayat(d["ayat"])} · {"مكية" if d["place"] == "meccan" else "مدنية"}</small></a></li>'
                    for s, d in sorted(kb.surahs.items()))
    body = f'''<p class="crumbs"><a href="../">الرئيسية</a> › القرآن الكريم</p>
<h1>القرآن الكريم: سور القرآن مع التفسير</h1>
<p class="lead">114 سورة و6236 آية برواية حفص بالرسم العثماني. لكل آية صفحة فيها التفسير الميسر والمختصر وتفسير الجلالين وابن كثير، والآيات المرتبطة بها، والأحاديث الصحيحة التي ذكرتها، وموضوعاتها وكلماتها.</p>
<ul class="surahs">{cards}</ul>'''
    urls.append(page('quran/', 'القرآن الكريم مكتوب كاملًا مع التفسير: 114 سورة | نور القرآن',
                     'القرآن الكريم مكتوبًا بالرسم العثماني، 114 سورة، ولكل آية التفسير الميسر وابن كثير والجلالين والآيات المرتبطة والأحاديث الصحيحة.',
                     body, 'quran-index'))
    by_surah = defaultdict(list)
    for vid in kb.vorder:
        by_surah[kb.verses[vid]['s']].append(kb.verses[vid])
    for s, d in sorted(kb.surahs.items()):
        vs = by_surah[s]
        depth = '../../'
        tcount = Counter(t for v in vs for t in kb.text_topics[v['id']] if t in site.published)
        tops = tcount.most_common(14)
        ch, cld = crumbs([('الرئيسية', ''), ('القرآن الكريم', 'quran/'), (f'سورة {d["name"]}', None)], depth)
        text = ''.join(f'<span class="ay" id="{v["a"]}"><span class="q">{E(v["text"])}</span> <a class="an" href="{v["a"]}/" aria-label="الآية {v["a"]}">﴿{v["a"]}﴾</a></span> ' for v in vs)
        prev_ = f'<a href="../{s - 1}/">→ سورة {E(kb.surahs[s - 1]["name"])}</a>' if s > 1 else '<span></span>'
        next_ = f'<a href="../{s + 1}/">سورة {E(kb.surahs[s + 1]["name"])} ←</a>' if s < 114 else '<span></span>'
        body = [ch, f'<h1>سورة {E(d["name"])}</h1>',
                f'<p class="meta"><span>{"مكية" if d["place"] == "meccan" else "مدنية"}</span><span>{n_ayat(d["ayat"])}</span><span>ترتيبها في المصحف {s}</span>'
                f'<span>ترتيب النزول {d["order"]}</span><span>تبدأ في الجزء {d["juz"]}، صفحة {d["page"]}</span></p>',
                mini_graph((f'سورة {d["name"]}', 'verse'), [(site.name(t), 'topic', site.tpath(t)) for t, _ in tops[:10]], depth) if tops else '',
                '<p class="note">اضغط رقم أي آية لتفتح تفسيرها والآيات المرتبطة بها والأحاديث التي ذكرتها.</p>',
                f'<div class="mushaf">{text}</div>', f'<p class="pager">{prev_}{next_}</p>']
        if tops:
            body.append(f'<h2>موضوعات سورة {E(d["name"])}</h2><ul class="chips">' + ''.join(
                f'<li><a href="{depth}{site.tpath(t)}">{E(site.name(t))} <small>{n_ayat(n)}</small></a></li>' for t, n in tops) + '</ul>')
        ld = [cld, {'@context': 'https://schema.org', '@type': 'Chapter', 'name': f'سورة {d["name"]}', 'position': s, 'inLanguage': 'ar',
                    'isPartOf': {'@type': 'Book', 'name': 'القرآن الكريم'}, 'url': BASE + f'quran/{s}/'}]
        urls.append(page(f'quran/{s}/', f'سورة {d["name"]} مكتوبة كاملة بالتشكيل مع التفسير | نور القرآن',
                         f'سورة {d["name"]} مكتوبة كاملة بالرسم العثماني ({n_ayat(d["ayat"])}، {"مكية" if d["place"] == "meccan" else "مدنية"})، ولكل آية التفسير الميسر وابن كثير والجلالين وموضوعاتها.',
                         '\n'.join(body), f'surah-{s}', ld))
        for i, v in enumerate(vs):
            urls.append(build_verse(site, v, vs[i - 1] if i else None, vs[i + 1] if i + 1 < len(vs) else None))
    return urls


def build_verse(site, v, prev_v, next_v):
    kb = site.kb
    s, a = v['s'], v['a']
    depth = '../../../'
    d = kb.surahs[s]
    lab = f'سورة {v["sname"]}، الآية {a}'
    ch, cld = crumbs([('الرئيسية', ''), ('القرآن الكريم', 'quran/'), (f'سورة {v["sname"]}', f'quran/{s}/'), (f'الآية {a}', None)], depth)
    topics = sorted((t for t in kb.text_topics[v['id']] if t in site.published), key=lambda t: -len(kb.links[t]))
    rel = [kb.verses[x] for x, _ in sorted(kb.related[v['id']].items(), key=lambda kv: (-kv[1], kb.verses[kv[0]]['s'], kb.verses[kv[0]]['a'])) if x in kb.verses][:8]
    hq = sorted((kb.hadith[h] for h in kb.quotes[v['id']]), key=lambda h: hadith_order(h['id']))[:5]
    words = [l for l in dict.fromkeys(kb.verse_lemmas[v['id']]) if l in site.word_slug]
    words.sort(key=lambda l: min([v['fold'].find(f) for f in kb.lemmas[l]['forms'] if f and f in v['fold']] or [999]))
    nodes = ([(site.name(t), 'topic', site.tpath(t)) for t in topics[:5]] + [(site.vlabel(r), 'verse', site.vpath(r)) for r in rel[:4]]
             + [(h['ref'], 'hadith', site.vpath(v) + '#hadith') for h in hq[:1]] + [(kb.lemmas[l]['label'], 'word', f'words/{site.word_slug[l]}/') for l in words[:3]])
    body = [ch, f'<h1>{E(lab)}</h1>',
            f'<div class="versebox"><p class="q big">{E(v["text"])}</p></div>',
            f'<p class="meta"><span>الجزء {v["juz"]}</span><span>صفحة {v["page"]}</span><span>{"مكية" if v["place"] == "meccan" else "مدنية"}</span>'
            f'<a href="../#{a}">الآية في سياق السورة</a><a href="https://quran.com/{s}/{a}" rel="noopener">استمع إليها</a></p>']
    tafs = []
    m = kb.muy.get((s, a))
    if m:
        tafs.append(('التفسير الميسر', m[1], True))
    mk = kb.mukh.get((s, a))
    if mk:
        tafs.append(('المختصر في التفسير', mk[1], False))
    jl = kb.jal.get((s, a))
    if jl:
        tafs.append((f'تفسير الجلالين{" (الآيات " + str(a) + "–" + str(jl[0]) + ")" if jl[0] > a else ""}', jl[1], False))
    body.append('<h2>تفسير الآية</h2><div class="tafsir">' + ''.join(
        f'<details{" open" if op else ""}><summary>{E(n)}</summary><p class="t">{E(t)}</p></details>' for n, t, op in tafs))
    ik_key = kb.ik_cover.get((s, a))
    if ik_key:
        to, text, _ = kb.ik[ik_key]
        if ik_key[1] == a:
            rng = f' (الآيات {a}–{to})' if to > a else ''
            paras = ''.join(f'<p class="t">{E(p)}</p>' for p in text.split('\n') if p.strip())
            body.append(f'<details id="ibnkathir"><summary>تفسير ابن كثير{rng}</summary><div class="ik">{paras}</div></details>')
        else:
            body.append(f'<p class="more">تفسير ابن كثير لهذه الآية ضمن تفسير الآيات {ik_key[1]}–{to}: <a href="../{ik_key[1]}/#ibnkathir">اقرأه هنا</a></p>')
    body.append('</div>')
    if nodes:
        body.append('<h2>روابط الآية</h2>' + mini_graph((f'{v["sname"]} {a}', 'verse'), nodes, depth))
    if topics:
        body.append('<h2>موضوعات الآية</h2><ul class="chips">' + ''.join(f'<li><a href="{depth}{site.tpath(t)}">{E(site.name(t))}</a></li>' for t in topics) + '</ul>')
    if rel:
        body.append('<h2>آيات مرتبطة</h2><p class="small">ذكرها ابن كثير عند تفسير هذه الآية أو ذكر هذه الآية عند تفسيرها.</p><ol class="list">'
                    + ''.join(verse_card(site, r, depth, tafsir=False) for r in rel) + '</ol>')
    if hq:
        body.append('<h2 id="hadith">أحاديث صحيحة ذكرت هذه الآية</h2><ol class="list">' + ''.join(hadith_card(site, h, depth) for h in hq) + '</ol>')
    if words:
        body.append('<h2>كلمات الآية في القرآن</h2><ul class="chips">' + ''.join(
            f'<li><a href="{depth}words/{site.word_slug[l]}/">{E(kb.lemmas[l]["label"])} <small>{len(kb.lemma_verses[l])}</small></a></li>' for l in words) + '</ul>')
    pv = f'<a href="../{prev_v["a"]}/">→ الآية {prev_v["a"]}</a>' if prev_v else (f'<a href="../../{s - 1}/">→ سورة {E(kb.surahs[s - 1]["name"])}</a>' if s > 1 else '<span></span>')
    nx = f'<a href="../{next_v["a"]}/">الآية {next_v["a"]} ←</a>' if next_v else (f'<a href="../../{s + 1}/">سورة {E(kb.surahs[s + 1]["name"])} ←</a>' if s < 114 else '<span></span>')
    body.append(f'<p class="pager">{pv}{nx}</p>')
    title = verse_title(v)
    desc = clip(f'تفسير {lab}: {m[1] if m else lab}', 155)
    ld = [cld, {'@context': 'https://schema.org', '@type': 'WebPage', 'name': lab, 'inLanguage': 'ar', 'url': BASE + site.vpath(v),
                'isPartOf': {'@type': 'WebSite', 'name': 'نور القرآن', 'url': BASE}}]
    return page(site.vpath(v), title, desc, '\n'.join(body), 'verse', ld)


# ---------------------------------------------------------------- words

def build_words(site):
    kb = site.kb
    urls, idx = [], []
    by_root = defaultdict(list)
    for l in site.word_slug:
        if kb.lemmas[l]['root']:
            by_root[kb.lemmas[l]['root']].append(l)
    for l, slug in site.word_slug.items():
        L = kb.lemmas[l]
        vs = sorted((kb.verses[x] for x in set(kb.lemma_verses[l])), key=lambda v: (v['s'], v['a']))
        depth = '../../'
        root = kb.roots.get(L['root'], '') if L['root'] else ''
        sib = sorted((x for x in by_root.get(L['root'], []) if x != l), key=lambda x: -len(kb.lemma_verses[x]))[:16]
        ch, cld = crumbs([('الرئيسية', ''), ('كلمات القرآن', 'words/'), (L['label'], None)], depth)
        surahs = Counter(v['sname'] for v in vs).most_common(6)
        body = [ch, f'<h1>كلمة «{E(L["label"])}» في القرآن الكريم</h1>',
                f'<p class="lead">وردت كلمة «{E(L["label"])}» وما تصرّف منها في {n_ayat(len(vs))} من القرآن الكريم'
                + (f'، وجذرها «{E(" ".join(root))}»' if root else '') + '. هذه مواضعها مرتبة بترتيب المصحف.</p>',
                mini_graph((L['label'], 'word'), [(kb.lemmas[x]['label'], 'word', f'words/{site.word_slug[x]}/') for x in sib[:6]]
                           + [(f'سورة {n}', 'verse', f'quran/{[v for v in vs if v["sname"] == n][0]["s"]}/') for n, _ in surahs[:4]], depth)]
        if L['forms']:
            body.append('<p class="small">صيغ الكلمة في القرآن (بلا تشكيل): ' + '، '.join(E(f) for f in L['forms'][:20]) + '</p>')
        body.append('<ol class="list">' + ''.join(verse_card(site, v, depth, tafsir=False) for v in vs[:100]) + '</ol>')
        if len(vs) > 100:
            body.append(f'<p class="more">هذه أول 100 آية من {len(vs)}. <a href="{depth}search/?q={E(L["fold"] or L["label"])}">ابحث عنها كلها</a>.</p>')
        if sib:
            body.append(f'<h2>كلمات من الجذر «{E(" ".join(root))}»</h2><ul class="chips">' + ''.join(
                f'<li><a href="../{site.word_slug[x]}/">{E(kb.lemmas[x]["label"])} <small>{len(kb.lemma_verses[x])}</small></a></li>' for x in sib) + '</ul>')
        body.append('<p class="small">بيانات الكلمات والجذور من Quranic Arabic Corpus (© 2011 Kais Dukes, GNU GPL) على نص Tanzil.</p>')
        urls.append(page(f'words/{slug}/', f'كلمة {L["label"]} في القرآن الكريم: {n_places(len(vs))} | نور القرآن',
                         f'مواضع كلمة «{L["label"]}» في القرآن الكريم ({n_ayat(len(vs))}) بالرسم العثماني، مع روابط تفسير كل آية والكلمات التي تشاركها الجذر.',
                         '\n'.join(body), 'word', [cld]))
        idx.append((l, slug, len(vs)))
    # Index: grouped by first letter.
    groups = defaultdict(list)
    for l, slug, n in idx:
        f = (kb.lemmas[l]['fold'] or fold(kb.lemmas[l]['label']))[:1]
        groups[f].append((l, slug, n))
    blocks = ''.join(f'<section class="group"><h2>{E(g)}</h2><ul class="chips">' + ''.join(
        f'<li><a href="{slug}/">{E(kb.lemmas[l]["label"])} <small>{n}</small></a></li>' for l, slug, n in sorted(items, key=lambda x: -x[2])[:120]) + '</ul></section>'
        for g, items in sorted(groups.items()))
    top = sorted(idx, key=lambda x: -x[2])[:40]
    body = f'''<p class="crumbs"><a href="../">الرئيسية</a> › كلمات القرآن</p>
<h1>كلمات القرآن الكريم ومواضعها</h1>
<p class="lead">{len(idx)} كلمة من كلمات القرآن، لكل كلمة صفحة فيها كل الآيات التي وردت فيها وما تصرّف منها، والكلمات التي تشاركها الجذر.</p>
<h2>الأكثر ورودًا</h2><ul class="chips">{''.join(f'<li><a href="{slug}/">{E(kb.lemmas[l]["label"])} <small>{n}</small></a></li>' for l, slug, n in top)}</ul>
{blocks}'''
    urls.insert(0, page('words/', 'كلمات القرآن الكريم: مواضع كل كلمة في القرآن | نور القرآن',
                        f'معجم لكلمات القرآن الكريم: {len(idx)} كلمة، ولكل كلمة كل الآيات التي وردت فيها، والكلمات التي تشاركها الجذر.', body, 'words-hub'))
    return urls


# ---------------------------------------------------------------- graph explorer, search, khatma, home

def build_graph(site, coll_counts):
    kb = site.kb
    order = sorted(site.published, key=lambda t: -len(kb.links[t]))
    idx = {t: i for i, t in enumerate(order)}

    def top(t):
        a = site.ancestors(t)
        return a[-1] if a else t
    tops = Counter(top(t) for t in order)
    gi = {g: i for i, (g, _) in enumerate(tops.most_common())}
    nodes = []
    for t in order:
        nv = sum(1 for x in kb.links[t] if x in kb.verses)
        nodes.append([site.slug[t], site.name(t), nv, len(kb.links[t]) - nv, gi[top(t)]])
    links = {}
    for t in order:
        p = kb.topics[t]['parent_id']
        if p in idx:
            links[(min(idx[t], idx[p]), max(idx[t], idx[p]))] = [idx[t], idx[p], 0, 1]
    for t in order:
        shared = Counter(o for x in kb.links[t] for o in kb.text_topics[x] if o != t and o in idx)
        for o, n in shared.most_common(8):
            if n >= 2:
                k = (min(idx[t], idx[o]), max(idx[t], idx[o]))
                links.setdefault(k, [idx[t], idx[o], n, 0])
    groups = [site.name(g) if g in kb.topics else g for g, _ in tops.most_common()]
    (OUT / 'data').mkdir(exist_ok=True)
    (OUT / 'data' / 'graph.json').write_text(json.dumps({'n': nodes, 'l': list(links.values()), 'g': groups}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    body = f'''<p class="crumbs"><a href="../">الرئيسية</a> › خريطة المعرفة</p>
<h1>خريطة المعرفة: موضوعات القرآن والسنة مترابطة</h1>
<p class="lead">{len(nodes)} موضوعًا و{len(links)} رابطًا. الخط بين موضوعين يعني أن أحدهما فرع من الآخر، أو أنهما يشتركان في آيات وأحاديث. اضغط موضوعًا لترى ما يرتبط به، ثم افتح صفحته.</p>
<div class="gtools noprint"><input id="gq" type="search" placeholder="ابحث عن موضوع في الخريطة" aria-label="ابحث عن موضوع في الخريطة" list="glist"><datalist id="glist"></datalist><button id="greset" type="button" class="btn ghost">عرض الكل</button></div>
<div class="gwrap"><div id="graph" class="graph" aria-label="خريطة تفاعلية للموضوعات"></div>
<aside id="gpanel" class="gpanel"><p class="small">اضغط أي دائرة في الخريطة. حجم الدائرة يدل على عدد النصوص، ولونها على الباب الذي ينتمي إليه.</p></aside></div>
<noscript><p class="note">الخريطة تحتاج JavaScript. تصفّح <a href="../topics/">قائمة الموضوعات</a> بدلًا منها.</p></noscript>
<h2>كيف بُنيت الخريطة؟</h2>
<p>ربطنا كل آية وكل حديث صحيح بموضوعاته بمساعدة الحاسوب، ثم راجعنا الروابط. الموضوعات التي تشترك في نصين أو أكثر يربطها خط، وكذلك كل موضوع بالموضوع الأعم منه. وفي كل صفحة آية خريطة صغيرة تربطها بموضوعاتها والآيات المرتبطة بها والأحاديث التي ذكرتها وكلماتها.</p>'''
    return page('graph/', 'خريطة المعرفة: موضوعات القرآن الكريم والسنة مترابطة | نور القرآن',
                f'خريطة تفاعلية لـ{len(nodes)} موضوعًا من القرآن الكريم والسنة الصحيحة وروابطها: اضغط موضوعًا لترى آياته وأحاديثه والموضوعات القريبة منه.',
                body, 'graph', extra_foot='\n<script src="https://cdn.jsdelivr.net/npm/force-graph@1.47.4/dist/force-graph.min.js" defer></script><script src="../assets/graph.js" defer></script>', wide=True)


def build_search(site):
    kb = site.kb
    order = sorted(site.published, key=lambda t: -len(kb.links[t]))
    idx = {t: i for i, t in enumerate(order)}
    tlist = []
    for t in order:
        al = json.loads(kb.topics[t]['aliases'] or '[]')
        tlist.append([site.slug[t], site.name(t), ' '.join(al + [kb.topics[t]['label_ar']]), len(kb.links[t])])
    for c in COLLECTIONS:
        tlist.append([c['slug'], c['name'], c['h1'], c['count']])
    vs = [kb.verses[x] for x in kb.vorder]
    snames = [kb.surahs[s]['name'] for s in range(1, 115)]
    vt = {}
    for v in vs:
        ids = sorted((idx[t] for t in kb.text_topics.get(v['id'], ()) if t in idx), key=lambda i: -tlist[i][3])
        if ids:
            vt[f"{v['s']}:{v['a']}"] = ids[:5]
    words = [[slug, kb.lemmas[l]['label'], ' '.join([kb.lemmas[l]['fold']] + kb.lemmas[l]['forms']), len(kb.lemma_verses[l])]
             for l, slug in sorted(site.word_slug.items(), key=lambda x: -len(kb.lemma_verses[x[0]]))]
    data = {'v': [[v['s'], v['a'], v['text'], v['fold']] for v in vs], 's': snames,
            'sf': [re.sub(r'^ال', '', fold(s)) for s in snames], 't': tlist, 'vt': vt, 'w': words}
    D = OUT / 'data'
    D.mkdir(exist_ok=True)
    (D / 'search.json').write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (D / 'tafsir.json').write_text(json.dumps([kb.muy.get((v['s'], v['a']), (0, ''))[1] for v in vs], ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    # Hadith: a word index split into small files by the first two letters, and the texts in blocks of 100.
    hl = sorted(kb.hadith.values(), key=lambda h: hadith_order(h['id']))
    (D / 'h' / 't').mkdir(parents=True, exist_ok=True)
    (D / 'h' / 'i').mkdir(parents=True, exist_ok=True)
    for b in range(0, len(hl), 100):
        (D / 'h' / 't' / f'{b // 100}.json').write_text(json.dumps([[h['ref'], h['url'], h['matn_ar'] or h['text_ar']] for h in hl[b:b + 100]],
                                                                    ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    post = defaultdict(lambda: defaultdict(list))
    for i, h in enumerate(hl):
        toks = set()
        for w in fold(h['matn_ar'] or h['text_ar']).split():
            if len(w) < 2:
                continue
            toks.add(w)
            c = core(w)
            toks.add(c)
            if len(w) >= 4 and w[0] in 'وف':
                toks.add(core(w[1:]))
        for tkn in toks:
            if len(tkn) >= 2:
                post[shard(tkn)][tkn].append(i)
    for k, d in post.items():
        (D / 'h' / 'i' / f'{k}.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    tries = ['الصبر', 'بر الوالدين', 'الرزق', '«إن مع العسر يسرا»', 'آية الكرسي', 'البقرة 255', 'التوكل', 'الاستغفار']
    body = f'''<p class="crumbs"><a href="../">الرئيسية</a> › البحث</p>
<h1>باحث قرآني: البحث في القرآن الكريم والسنة</h1>
<p class="lead">ابحث في آيات القرآن الكريم، وفي {len(tlist)} موضوعًا، وفي {len(words)} كلمة من كلمات القرآن، وفي التفسير الميسر، وفي {len(hl)} حديثًا صحيحًا من البخاري ومسلم. البحث يتجاهل التشكيل والهمزات، ويعمل في متصفحك دون إرسال شيء.</p>
<form role="search" class="noprint bigsearch"><input id="q" type="search" name="q" placeholder="مثال: الصبر، أو: واصبر وما صبرك" aria-label="ابحث في القرآن والسنة" autocomplete="off"></form>
<p class="row noprint">{''.join(f'<button type="button" class="chip" data-try="{E(x.replace("آية الكرسي", "الله لا اله الا هو الحي القيوم"))}">{E(x)}</button>' for x in tries)}</p>
<div class="tabs noprint" role="tablist"><button type="button" data-in="q" aria-selected="true">القرآن والموضوعات</button><button type="button" data-in="t">التفسير الميسر</button><button type="button" data-in="h">الأحاديث الصحيحة</button></div>
<div class="note">طرق البحث: كلمات متفرقة (تظهر النصوص التي فيها كل الكلمات)، أو عبارة بين «» لتطابق كما هي، أو رقم الآية مثل «2:255» أو «البقرة 255».</div>
<div id="hits" class="hits" aria-live="polite"></div>'''
    return page('search/', 'باحث قرآني: البحث في القرآن الكريم والتفسير والحديث بالكلمة والموضوع | نور القرآن',
                'ابحث في آيات القرآن الكريم بالكلمة أو العبارة أو رقم الآية، وفي موضوعات القرآن والسنة، والتفسير الميسر، والأحاديث الصحيحة. بلا تشكيل، بلا إعلانات.',
                body, 'search')


def core(w):
    if re.fullmatch(r'[وفب]?الله(م)?', w):
        return w
    return re.sub(r'^(?:وال|بال|فال|كال|لل|ال)(?=...)', '', w)


def shard(tkn):
    return ''.join(f'{ord(ch):x}' for ch in tkn[:2])


def build_khatma(site):
    kb = site.kb
    d = json.loads(PAGES_JSON.read_text(encoding='utf-8'))
    ptitles = [p['titleArabic'] for p in d['pages']]
    assert len(ptitles) == 604
    juz_start = kb.juz_start
    assert len(juz_start) == 30 and juz_start[0] == 1
    urls = []
    pagedata = json.dumps({'t': ptitles, 'j': juz_start}, ensure_ascii=False)
    rows = ''.join(f'<tr><td>{j}</td><td>الجزء {j}<br><small>من ص {juz_start[j - 1]} ({E(ptitles[juz_start[j - 1] - 1])})</small></td>'
                   f'<td>{(juz_start[j] if j < 30 else 605) - juz_start[j - 1]}</td></tr>' for j in range(1, 31))
    body = f'''<p class="crumbs"><a href="../../">الرئيسية</a> › الختمة</p>
<h1>جدول ختمة رمضان</h1>
<p class="lead">اختر عدد الختمات وعدد الأيام، فيظهر لك ورد كل يوم بأرقام صفحات مصحف المدينة (604 صفحات)، ويمكن تقسيمه على الصلوات الخمس. اطبعه أو احفظه صورة.</p>
<div class="form noprint">
<div><label for="k">عدد الختمات</label><select id="k"><option>1</option><option>2</option><option>3</option><option>4</option><option>5</option></select></div>
<div><label for="days">عدد الأيام</label><select id="days"><option>30</option><option>29</option><option>20</option><option>15</option><option>10</option><option>7</option></select></div>
<div><label for="start">أول يوم (اختياري)</label><input id="start" type="date"></div>
<div><label class="check"><input id="split" type="checkbox" checked> قسّم الورد على الصلوات الخمس</label></div>
</div>
<p id="summary" class="note"></p>
<p class="noprint"><button id="print" type="button" class="btn ghost">اطبع الجدول</button></p>
<div id="plan"><table><thead><tr><th>اليوم</th><th>الورد</th><th>صفحات</th></tr></thead><tbody>{rows}</tbody></table></div>
<h2>كم صفحة أقرأ في اليوم لأختم في رمضان؟</h2>
<p>لختمة واحدة في 30 يومًا تقرأ جزءًا في اليوم، أي نحو 20 صفحة، وهي 4 صفحات بعد كل صلاة. لختمتين تقرأ جزأين في اليوم (نحو 40 صفحة، 8 بعد كل صلاة)، ولثلاث ختمات 3 أجزاء (نحو 60 صفحة).</p>
<p>وإن أردت أن تختم مع أهلك أو أصحابك فكل واحد يأخذ جزءًا أو أكثر: <a href="../khatma-jamaiya/">طريقة الختمة الجماعية</a>. وبعد الختم: <a href="../dua-khatm-al-quran/">ما يُدعى به عند ختم القرآن</a>. وانظر <a href="../../topics/ramadan/">آيات وأحاديث عن رمضان</a>.</p>
<script type="application/json" id="pagedata">{pagedata.replace("</", "<\\/")}</script>'''
    urls.append(page('khatma/jadwal-khatmat-ramadan/', 'جدول ختمة رمضان: ورد يومي بالصفحات لختمة أو أكثر | نور القرآن',
                     'جدول ختمة القرآن في رمضان: اختر عدد الختمات والأيام فيظهر ورد كل يوم بالصفحات والأجزاء، مقسمًا على الصلوات الخمس. للطباعة، بلا إعلانات.',
                     body, 'ramadan-plan'))
    body = '''<p class="crumbs"><a href="../../">الرئيسية</a> › الختمة</p>
<h1>الختمة الجماعية: كيف تختمون القرآن معًا</h1>
<p class="lead">الختمة الجماعية أن يقتسم الأهل أو الأصحاب أجزاء القرآن الثلاثين، فيقرأ كل واحد ما أخذه، حتى تُقرأ الأجزاء كلها. تصلح للعائلة في رمضان، ولحلقة المسجد، ولمجموعة العمل.</p>
<h2>وزّع الأجزاء على الأسماء</h2>
<p>اكتب الأسماء، كل اسم في سطر، فتُوزّع الأجزاء الثلاثون بينهم بالتساوي، وتظهر رسالة جاهزة لمجموعة واتساب.</p>
<div class="noprint"><label for="gtitle">اسم الختمة</label><input id="gtitle" type="text" placeholder="ختمة العائلة في رمضان">
<label for="names">الأسماء</label><textarea id="names" placeholder="أحمد&#10;فاطمة&#10;محمد&#10;مريم"></textarea></div>
<p class="share" id="gout" aria-live="polite"></p>
<p class="noprint"><a id="gwa" class="btn" hidden href="#" rel="noopener">أرسلها في واتساب</a></p>
<h2>تابعوا من أنهى جزءه</h2>
<p>في تطبيق نور القرآن تنشئ الختمة، وترسل رابط الدعوة في واتساب، فيختار كل واحد جزءه، ويرى الجميع ما قُرئ وما بقي حتى تكتمل الختمة، دون رسائل «تم» المتفرقة.</p>
<h2>ختمة ودعاء لمن توفي</h2>
<p>يجتمع كثير من الأهل على ختمة يدعون بعدها لقريب توفي. والدعاء للميت ينفعه باتفاق أهل العلم، فاجعلوا الختمة مناسبةً للدعاء له. أما إهداء ثواب القراءة نفسها للميت ففيه خلاف معروف بين العلماء، فاسأل من تثق بعلمه.</p>
<h2>تنبيه</h2>
<p>تقسيم الأجزاء ينظّم القراءة بين المجموعة، لكن كل قارئ له أجر ما قرأ هو، ولا يُعدّ وحده قد ختم القرآن. ومن أراد ختمة كاملة لنفسه فهذا <a href="../jadwal-khatmat-ramadan/">جدول ختمة رمضان</a>.</p>'''
    urls.append(page('khatma/khatma-jamaiya/', 'الختمة الجماعية: توزيع أجزاء القرآن على العائلة والأصحاب | نور القرآن',
                     'كيف تنظم ختمة جماعية للقرآن مع العائلة أو الأصحاب: وزّع الأجزاء الثلاثين على الأسماء، وأرسل الرسالة في واتساب، وتابعوا من أنهى جزءه.',
                     body, 'group-khatma',
                     {'@context': 'https://schema.org', '@type': 'HowTo', 'name': 'كيف تنظم ختمة جماعية للقرآن', 'inLanguage': 'ar',
                      'step': [{'@type': 'HowToStep', 'text': 'اكتب أسماء المشاركين، كل اسم في سطر.'},
                               {'@type': 'HowToStep', 'text': 'وزّع الأجزاء الثلاثين بينهم بالتساوي.'},
                               {'@type': 'HowToStep', 'text': 'أرسل التوزيع إلى مجموعة واتساب، ويكتب كل واحد «تم» إذا أنهى جزءه.'}]}))
    quran_duas = ['2:127', '2:201', '2:286', '3:8', '3:193', '7:23', '14:40', '14:41', '17:24', '25:74', '46:15', '59:10']
    qhtml = ''.join(f'<li class="card"><p class="dua">{E(kb.v(k)["text"])}</p><div class="ref"><b><a href="../../{site.vpath(kb.v(k))}">{E(site.vlabel(kb.v(k)))}</a></b></div></li>' for k in quran_duas)
    hd = []
    for hid in ['h:bukhari:6389', 'h:muslim:2721a', 'h:muslim:2720']:
        h = kb.hadith[hid]
        m = re.search('\u200f\\s*"\u200f?\\s*(.+?)\\s*\u200f?"', h['text_ar'], re.S)
        words = m.group(1).strip() if m else h['text_ar']
        assert words in h['text_ar']
        hd.append(f'<li class="card"><p class="dua">{E(words)}</p><div class="ref"><b>{E(h["ref"])}</b><a href="{E(h["url"])}" rel="noopener">الحديث كاملًا</a></div></li>')
    body = f'''<p class="crumbs"><a href="../../">الرئيسية</a> › الختمة</p>
<h1>دعاء ختم القرآن</h1>
<p class="lead">لم يثبت عن النبي ﷺ دعاء مخصوص يقال عند ختم القرآن. وصحّ عن أنس بن مالك رضي الله عنه أنه كان إذا ختم القرآن جمع أهله ودعا لهم (رواه الدارمي، وصحّح إسناده النووي وابن حجر). فادعُ بما تحب، ومن أجمع الدعاء ما جاء في القرآن والسنة الصحيحة، وهذه منه:</p>
<h2>أدعية من القرآن الكريم</h2>
<ol class="list">{qhtml}</ol>
<h2>أدعية من السنة الصحيحة</h2>
<ol class="list">{''.join(hd)}</ol>
<h2>أما الدعاء المشهور «اللهم ارحمني بالقرآن...»</h2>
<p>الدعاء الطويل المتداول باسم «دعاء ختم القرآن» لا تصح نسبته إلى النبي ﷺ ولا إلى شيخ الإسلام ابن تيمية كما يُكتب في آخر بعض المصاحف، ولا حرج في الدعاء بما فيه من معانٍ حسنة دون اعتقاد أنه سنة. انظر <a href="https://islamqa.info/ar/answers/65581" rel="noopener">هل في السنة دعاء بعد ختم القرآن؟</a></p>
<h2>اختموا معًا</h2>
<p>اجمع أهلك على ختمة في رمضان، ثم اجتمعوا للدعاء كما كان يفعل أنس رضي الله عنه: <a href="../khatma-jamaiya/">الختمة الجماعية</a> · <a href="../jadwal-khatmat-ramadan/">جدول ختمة رمضان</a></p>'''
    urls.append(page('khatma/dua-khatm-al-quran/', 'دعاء ختم القرآن: ما ثبت فيه وأدعية من القرآن والسنة | نور القرآن',
                     'دعاء ختم القرآن الكريم: ما صح عن أنس رضي الله عنه عند الختم، وأدعية جامعة من القرآن وصحيحي البخاري ومسلم، وحكم الدعاء المشهور في آخر المصحف.',
                     body, 'dua-khatm'))
    return urls


def build_home(site, n_topics, n_words):
    kb = site.kb
    popular = ['c:al-sabr', 'c:birr-al-walidayn', 'c:al-tawba', 'c:ahkam-al-du3a2', 'c:istighfar', 'c:at-tawakkul', 'c:al-jannah', 'c:sadaqah']
    pop = [t for t in popular if t in site.published]
    if len(pop) < 6:
        pop += [t for t in sorted(site.published, key=lambda x: -len(kb.links[x])) if t not in pop][:8 - len(pop)]
    chips = ''.join(f'<li><a href="{site.tpath(t)}">{E(site.name(t))}</a></li>' for t in pop) + ''.join(
        f'<li><a href="topics/{c["slug"]}/">{E(c["name"])}</a></li>' for c in COLLECTIONS)
    sur = ''.join(f'<li><a href="quran/{s}/"><span class="no">{s}</span><b>{E(kb.surahs[s]["name"])}</b></a></li>' for s in [1, 2, 18, 36, 55, 56, 67, 112])
    n_h = len(kb.hadith)
    body = f'''<section class="hero">
<h1>نور القرآن<span>القرآن الكريم والسنة الصحيحة، مترابطة</span></h1>
<p class="lead">ابحث في القرآن الكريم وتفسيره والأحاديث الصحيحة بالكلمة أو الموضوع، وتنقّل بين الآية وتفسيرها وموضوعاتها والآيات المرتبطة بها والأحاديث التي ذكرتها.</p>
{hero_cta()}
<form class="bigsearch" action="search/" method="get" role="search"><input type="search" name="q" placeholder="ابحث: الصبر، الرزق، البقرة 255، «إن مع العسر يسرا»" aria-label="ابحث في القرآن والسنة"></form>
<ul class="stats"><li><b>6236</b>آية</li><li><b>4</b>تفاسير</li><li><b>{n_h:,}</b>حديثًا صحيحًا</li><li><b>{n_topics}</b>موضوعًا</li><li><b>{n_words:,}</b>كلمة</li></ul>
</section>
<ul class="tiles">
<li><a href="quran/"><b>القرآن الكريم</b><span>114 سورة، ولكل آية صفحة بتفسيرها وروابطها</span></a></li>
<li><a href="graph/"><b>خريطة المعرفة</b><span>الموضوعات مترابطة في خريطة تفاعلية</span></a></li>
<li><a href="topics/"><b>الموضوعات</b><span>آيات وأحاديث صحيحة لكل موضوع</span></a></li>
<li><a href="words/"><b>كلمات القرآن</b><span>مواضع كل كلمة وكلمات جذرها</span></a></li>
<li><a href="search/"><b>باحث قرآني</b><span>في القرآن والتفسير والحديث</span></a></li>
<li><a href="khatma/jadwal-khatmat-ramadan/"><b>جدول ختمة رمضان</b><span>ورد يومي بالصفحات، وختمة جماعية</span></a></li>
</ul>
<h2>موضوعات يبحث عنها الناس</h2><ul class="chips">{chips}</ul>
<h2>سور يكثر قراءتها</h2><ul class="surahs">{sur}</ul>
<p class="more"><a href="quran/">كل السور ←</a> · <a href="ayat-quraniya/">آيات قرآنية حسب الموضوع ←</a></p>'''
    return page('', 'نور القرآن: القرآن الكريم مع التفسير والأحاديث الصحيحة',
                'القرآن الكريم مكتوبًا مع التفسير الميسر وابن كثير والجلالين، وأحاديث البخاري ومسلم، وموضوعات القرآن والسنة في خريطة مترابطة، وباحث قرآني. بلا إعلانات.',
                body, 'home', {'@context': 'https://schema.org', '@type': 'WebSite', 'name': 'نور القرآن', 'url': BASE, 'inLanguage': 'ar',
                               'potentialAction': {'@type': 'SearchAction', 'target': BASE + 'search/?q={search_term_string}', 'query-input': 'required name=search_term_string'}})


# ---------------------------------------------------------------- main

def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / 'assets').mkdir(parents=True)
    for f in ('site.css', 'site.js', 'graph.js'):
        shutil.copyfile(ROOT / 'src' / f, OUT / 'assets' / f)
    for f in ('privacy.html', 'support.html'):
        shutil.copyfile(ROOT / 'src' / f, OUT / f)
    from PIL import Image
    Image.open(ICON).convert('RGB').resize((192, 192), Image.LANCZOS).save(OUT / 'assets' / 'noor-icon.png')
    kb = KB()
    site = Site(kb)
    turls, index = build_topics(site)
    curls = build_collections(site)
    hub = build_topics_hub(site, index)
    aurl = build_ayat_hub(site)
    qurls = build_quran(site)
    wurls = build_words(site)
    gurl = build_graph(site, None)
    surl = build_search(site)
    kurls = build_khatma(site)
    home = build_home(site, len(index) + len(COLLECTIONS), len(site.word_slug))
    (OUT / '404.html').write_text((OUT / 'index.html').read_text(encoding='utf-8').replace('<head>', f'<head><base href="{BASE}">', 1).replace(
        '<section class="hero">', '<section class="hero"><p class="note">لم نجد هذه الصفحة. ابحث عمّا تريد أو ابدأ من هنا.</p>', 1), encoding='utf-8')
    (OUT / '.nojekyll').write_text('')
    urls = [home, gurl, surl, hub, aurl] + kurls + curls + turls + qurls + wurls + [BASE + 'privacy.html', BASE + 'support.html']
    sm = OUT / 'sitemap.xml'
    sm.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                  + ''.join(f'<url><loc>{E(u)}</loc></url>\n' for u in urls) + '</urlset>\n', encoding='utf-8')
    (OUT / 'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n', encoding='utf-8')
    (OUT / 'CNAME').write_text('noor.idealailabs.com\n', encoding='utf-8')  # GitHub Pages custom address: without it the site goes down
    return urls, kb


def check(urls, kb):
    """Every verse, tafsir passage and hadith shown must be byte-identical to the stored text."""
    vt = {v['text'] for v in kb.verses.values()}
    ht = {h['text_ar'] for h in kb.hadith.values()} | {h['matn_ar'] for h in kb.hadith.values() if h['matn_ar']}
    tt = {t for d in (kb.muy, kb.mukh, kb.jal) for _, t in d.values()}
    ik = {p for _, text, _ in kb.ik.values() for p in text.split('\n')}
    shown = 0
    for u in urls:
        if not u.endswith('/'):
            continue
        t = (OUT / u[len(BASE):] / 'index.html').read_text(encoding='utf-8')
        assert t.count('<h1>') == 1 and 'utm_campaign' in t, u
        assert t.count('class="appbar"') == 1 and 'utm_campaign%3Dtop-bar' in t, u  # the app bar, once per page
        for m in re.finditer(r'<(?:p|span) class="q(?: big)?">(.*?)</(?:p|span)>', t, re.S):
            assert html.unescape(m.group(1)) in vt, u; shown += 1
        for m in re.finditer(r'<p class="h">(.*?)</p>', t, re.S):
            assert html.unescape(m.group(1)) in ht, u; shown += 1
        for m in re.finditer(r'<p class="t">(.*?)</p>', t, re.S):
            x = html.unescape(m.group(1))
            assert x in tt or x in ik, u; shown += 1
    return shown


if __name__ == '__main__':
    made, kb = build()
    print(len(made), 'urls;', check(made, kb), 'texts checked against the knowledge base')
