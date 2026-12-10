"""My checks for product names, accessories and follow-up filters."""
import json
from pathlib import Path
from chatbot import showroom_reply, details
from catalog import products, normalise
checks=[]
def check(name, ok):
    checks.append({'case': name, 'passed': bool(ok)})
    print(('PASS: ' if ok else 'FAIL: ')+name)

def names(answer):
    return [normalise(p['name']) for p in answer.get('products', [])]

for query in ['плакар еда', 'plakar eda', 'плакар еда 200']:
    answer=showroom_reply(query)
    check(query, bool(names(answer)) and all('eda' in n.split() for n in names(answer)) and ('200' not in query or all('200' in n.split() for n in names(answer))))
answer=showroom_reply('плакар еда')
answer=showroom_reply('само бел', answer['context'])
check('Eda + white follow-up', bool(names(answer)) and all('eda' in n.split() for n in names(answer)) and all('white' in p['colours'] for p in answer['products']))
for query in ['кревети до 8000 денари', 'beds up to 8000 denars']:
    answer=showroom_reply(query)
    check(query, bool(names(answer)) and all(not p.get('is_accessory') and p['category']=='bed' and p['price_mkd']<=8000 for p in answer['products']))
answer=showroom_reply('фиока за кревет')
check('Drawers only when requested', bool(names(answer)) and all('fioka' in n.split() for n in names(answer)))
check('Unknown model gives no matches', showroom_reply('плакар непостоечки')['reason']=='no_matches')
answer=showroom_reply('Плакари до 8000 денари')
check('Wardrobes exclude shelves',bool(names(answer)) and all(not p.get('is_accessory') and 'biblioteka' not in normalise(p['name']) for p in answer['products']))
answer=showroom_reply('до 100 см', answer['context'])
check('Width follow-up',bool(names(answer)) and all(p['external_width_cm'] is not None and p['external_width_cm']<=100 and p['price_mkd']<=8000 for p in answer['products']))
check('Negative budget rejected',showroom_reply('кревет до -100 денари')['reason']=='invalid_filter')
check('Zero budget no matches',showroom_reply('кревет до 0 денари')['reason']=='no_matches')
variable=next(p for p in products() if p.get('price_is_from'))
check('Starting price explained', 'почетна' in details(variable,'Цена',{})['answer'])
answer=showroom_reply('кревет 120x200 до 100000 денари')
check('Size plus budget excludes unverified variant prices', all(not p.get('price_is_from') for p in answer.get('products',[])))
check('Order tracking remains unsupported',showroom_reply('Каде е мојата нарачка?').get('handoff') is True)
output=Path(__file__).parent/'evidence';output.mkdir(exist_ok=True)
(output/'search_fix_checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2))
assert all(c['passed'] for c in checks)
print(f'{len(checks)}/{len(checks)} passed')
