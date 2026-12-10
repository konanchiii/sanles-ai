"""Read-only WooCommerce import. Never changes the real shop."""
import html
import json
import re
import threading
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.parse import urlparse
"""FAQ matching and furniture search for the Sanles chatbot."""

import json
import re
import unicodedata
from pathlib import Path


ROOT = Path(__file__).parent

FALLBACK = (
    "За ова прашање немам потврдена информација. "
    "Ве молиме контактирајте го Санлес."
)

CYR = dict(
    zip(
        "абвгдѓежзѕијклљмнњопрстќуфхцчџш",
        [
            "a", "b", "v", "g", "d", "gj", "e", "zh",
            "z", "dz", "i", "j", "k", "l", "lj", "m",
            "n", "nj", "o", "p", "r", "s", "t", "kj",
            "u", "f", "h", "c", "ch", "dj", "sh",
        ],
    )
)


def normalise(text):
    """Convert text into a consistent format for matching."""
    text = unicodedata.normalize("NFKC", text).lower()
    text = "".join(CYR.get(character, character) for character in text)

    replacements = [
        ("č", "ch"),
        ("š", "sh"),
        ("ž", "zh"),
        ("ć", "kj"),
        ("đ", "dj"),
    ]

    for original, replacement in replacements:
        text = text.replace(original, replacement)

    return " ".join(re.findall(r"[a-z0-9]+", text))


def read_json(name):
    """Read current data, including manually updated prices."""
    path = ROOT / "data" / name
    return json.loads(path.read_text(encoding="utf-8"))




URL = 'https://sanles.mk/wp-json/wc/store/v1/products'
LOCK = threading.Lock()

def plain(value):
    return ' '.join(html.unescape(re.sub('<[^>]+>', ' ', value or '')).split())

def safe_url(value):
    parsed = urlparse(value or '')
    return value if parsed.scheme == 'https' and parsed.hostname in {'sanles.mk', 'www.sanles.mk'} else ''

def is_accessory(name):
    # A drawer is not a complete bed.
    return bool(re.search(r'\b(fiok\w*|mehaniz\w*|podnic\w*|letvic\w*|nogark\w*|dodatok|polic\w*|drawer\w*|accessor\w*)', normalise(name)))


def classify(name, categories):
    if is_accessory(name):
        return 'other'
    if any(t in normalise(name) for t in ['bibliotek', 'chevlarnik', 'chevlar', 'ogledal']):
        return 'other'
    text = normalise(name + ' ' + ' '.join(c['name'] for c in categories))
    for stems, category in [(['plakar'], 'wardrobe'), (['natkasn', 'nokjna'], 'nightstand'),
                            (['komod'], 'dresser'), (['biro'], 'desk'), (['dushek'], 'mattress'),
                            (['krevet', 'krevет', 'lezhaj', 'beds'], 'bed'), (['masa'], 'table'),
                            (['stolic'], 'chair'), (['sofa', 'garnitur'], 'sofa')]:
        if any(stem in text for stem in stems):return category
    # Some category labels mix Latin K with Cyrillic letters.
    if any(c.get('slug') == 'beds' for c in categories):return 'bed'
    return 'other'

def convert(item, old):
    prices = item.get('prices', {})
    if prices.get('currency_code') != 'MKD' or not prices.get('price'):return None
    scale = 10 ** int(prices.get('currency_minor_unit', 0))
    name = plain(item['name'])
    description = plain(item.get('short_description')) + ' ' + plain(item.get('description'))
    source = safe_url(item.get('permalink'))
    original = old.get(source, {})
    width_match = re.search(r'ширина\s*[:\-]?\s*(\d+(?:[.,]\d+)?)\s*(?:см|cm)', description, re.I)
    width = float(width_match.group(1).replace(',', '.')) if width_match else original.get('external_width_cm')
    title = normalise(name)
    colours = []
    for pattern, colour in [(r'\bbel\w*','white'),(r'artisan|artizan','artisan'),(r'antracit','anthracite'),(r'\bcrn\w*','black'),(r'\bsiv\w*','grey')]:
        if re.search(pattern,title):colours.append(colour)
    if original.get('colour') and original['colour'] not in colours:colours.append(original['colour'])
    sizes = re.findall(r'\b(\d{2,3})\s*[xх×*]\s*(\d{2,3})\b', name)
    mattress = [f'{min(int(a),int(b))}x{max(int(a),int(b))}' for a,b in sizes] if classify(name,item.get('categories',[]))=='bed' else []
    if classify(name,item.get('categories',[]))=='bed':
        for category in item.get('categories',[]):
            found=re.findall(r'(\d{2,3})\s*[xх×*]\s*(\d{2,3})',category['name'])
            if len(found)==1:
                a,b=found[0];mattress.append(f'{min(int(a),int(b))}x{max(int(a),int(b))}')
    if original.get('mattress_cm'):
        numbers=re.findall(r'\d+',original['mattress_cm'])
        if len(numbers)==2: mattress.append('x'.join(numbers))
    images=item.get('images',[])
    current=float(prices['price'])/scale
    regular=float(prices.get('regular_price') or prices['price'])/scale
    return {'id':'WC'+str(item['id']),'woo_id':item['id'],'name':name,
            'category':classify(name,item.get('categories',[])), 'colour':colours[0] if colours else None,
            'colours':colours,'price_mkd':current,'regular_price_mkd':regular,
            'on_sale':bool(item.get('on_sale')) and regular>current,
            'price_is_from':bool(prices.get('price_range')),
            'external_width_cm':width,'mattress_cm':original.get('mattress_cm'),
            'mattress_sizes':list(set(mattress)), 'source_url':source,
            'image_url':safe_url(images[0].get('thumbnail') or images[0].get('src')) if images else '',
            'image_full_url':safe_url(images[0].get('src')) if images else '',
            'description':description.strip(),
            'attributes':[{'name':plain(a['name']),'values':[plain(t['name']) for t in a.get('terms',[])]} for a in item.get('attributes',[])],
            'website_in_stock':item.get('is_in_stock'),
            'checked_on':datetime.now(timezone.utc).isoformat()}

def sync_catalog():
    with LOCK:
        old={p['source_url']:p for p in read_json('products.json')}
        products=[]
        total_pages=1
        for page in range(1,11):
            req=Request(f'{URL}?per_page=100&page={page}',headers={'User-Agent':'SanlesCoursePrototype/1.0','Accept':'application/json'})
            with urlopen(req,timeout=20) as response:
                if page==1:total_pages=int(response.headers.get('X-WP-TotalPages','1'))
                batch=json.load(response)
            if not isinstance(batch,list):raise ValueError('Unexpected catalog response')
            for item in batch:
                product=convert(item,old)
                if product and product['source_url']:products.append(product)
            if page>=total_pages:break
        products=list({p['id']:p for p in products}.values())
        if not products:raise ValueError('Empty catalog; keeping previous saved data')
        meta={'synced_at':datetime.now(timezone.utc).isoformat(),'count':len(products),'source':URL,
              'complete':total_pages<=10,'mode':'Public read-only catalog snapshot. Refresh to update prices.'}
        # Replace the file only after a successful download.
        for filename,data in [('catalog.json',products),('catalog_meta.json',meta)]:
            target=ROOT/'data'/filename;temporary=target.with_suffix('.tmp')
            temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');temporary.replace(target)
        return meta

def products():
    path=ROOT/'data'/'catalog.json'
    rows = json.loads(path.read_text(encoding='utf-8')) if path.exists() else read_json('products.json')
    # Also repair old saved catalogs without requiring internet.
    for row in rows:
        if is_accessory(row['name']):
            row['category'] = 'other'
            row['is_accessory'] = True
        elif any(t in normalise(row['name']) for t in ['bibliotek', 'chevlarnik', 'chevlar', 'ogledal']):
            row['category'] = 'other'
    return rows

def metadata():
    path=ROOT/'data'/'catalog_meta.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'count':len(products()),'synced_at':None,'mode':'Original sample dataset'}

if __name__=='__main__':
    try:print(json.dumps(sync_catalog(),ensure_ascii=False,indent=2))
    except Exception as error:print('Catalog refresh failed. Previous data kept:',error);raise SystemExit(1)
