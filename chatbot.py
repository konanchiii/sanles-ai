"""Predict an FAQ topic, then read its saved answer."""
from functools import lru_cache
import joblib
import numpy as np
from catalog import ROOT, FALLBACK, normalise, read_json

MODEL_PATH = ROOT / 'models' / 'intent_model.joblib'

@lru_cache(maxsize=1)
def load_model():
    # Only load the model I trained locally.
    return joblib.load(MODEL_PATH)

def predict_topic(bundle, message):
    text = normalise(message)
    if len(text.split()) < 2:
        return 'UNKNOWN', 0.0, 0.0
    features = bundle['vectorizer'].transform([text])
    scores = bundle['classifier'].predict_proba(features)[0]
    order = np.argsort(scores)
    best = int(order[-1])
    confidence = float(scores[best])
    margin = confidence - float(scores[order[-2]])
    label = str(bundle['classifier'].classes_[best])
    if confidence < bundle['threshold'] or margin < bundle['margin']:
        label = 'UNKNOWN'
    return label, confidence, margin

def ai_answer(message):
    if not MODEL_PATH.exists():
        return {'id': None, 'answer': 'Моделот не е подготвен. Стартувајте train.py.',
                'reason': 'model_not_trained', 'method': 'ai'}
    label, confidence, margin = predict_topic(load_model(), message)
    row = next((r for r in read_json('faqs_mk.json') if r['id'] == label), None)
    # Answers stay editable without retraining.
    return {'id': row['id'] if row else None,
            'answer': row['answer'] if row else FALLBACK,
            'reason': 'trained_classifier' if row else 'low_confidence',
            'method': 'ai', 'confidence': round(confidence, 4),
            'margin': round(margin, 4)}

import re
from catalog import products, metadata

CATEGORIES = {'plakar': 'wardrobe', 'krevet': 'bed', 'komod': 'dresser', 'masa': 'table'}
COLOURS = {'bel': 'white', 'bela': 'white', 'belo': 'white', 'beli': 'white',
           'artisan': 'artisan', 'artizan': 'artisan', 'crn': 'black', 'crna': 'black',
           'white': 'white', 'black': 'black', 'grey': 'grey', 'siv': 'grey', 'siva': 'grey', 'sin': 'blue', 'sina': 'blue', 'rozov': 'pink'}


def response(answer, context=None, reason='clarification', **extra):
    return {'id': None, 'answer': answer, 'method': 'hybrid', 'reason': reason,
            'context': context or {}, **extra}


def hybrid_faq(message):
    q = normalise(message)
    # These services are outside this prototype.
    unsupported = ['german', 'srbija', 'albanija', 'kosovo', 'bugarija', 'grcija',
                   'garanc', 'reklamac', 'otkaz', 'rati', 'paypal', 'bitcoin',
                   'kade e moj', 'kade mi e', 'narachka broj', 'naracka broj',
                   'sled', 'denes', 'utre', 'prognoz', 'vremeto', 'zalih', 'zaliha']
    if any(term in q for term in unsupported):
        return response(FALLBACK, reason='scope_guard')
    if ('dostav' in q or 'ispor' in q) and any(x in q for x in ['montazh', 'montaz', 'sklop']):
        return response('Ве молиме поставете едно прашање: за достава или за монтажа.', reason='multiple_topics')
    if 'boj' in q and any(x in q for x in ['plakar', 'komod', 'biro']):
        return response(FALLBACK, reason='scope_guard')
    if q in {'cena', 'ceni', 'kolku', 'koga', 'boja'}:
        return response('За што прашувате: цена на производ, достава или монтажа?')
    answer = ai_answer(message)
    answer.update(method='hybrid', context={})
    return answer


CATS={**CATEGORIES,'biro':'desk','natkasn':'nightstand','dushek':'mattress','dusek':'mattress',
      'stolic':'chair','sofa':'sofa','garnitur':'sofa','wardrobe':'wardrobe','bed':'bed','drawer':'other','fiok':'other'}
COLORS={**COLOURS,'antracit':'anthracite','antracitna':'anthracite','belo':'white'}
LABELS={'wardrobe':'плакар','bed':'кревет','dresser':'комода','table':'маса','desk':'биро',
        'nightstand':'наткасна','mattress':'душек','chair':'столица','sofa':'гарнитура','other':'мебел'}

def clean(value, items):
    if not isinstance(value,dict):return {}
    state={}
    if value.get('category') in LABELS:state['category']=value['category']
    if value.get('colour') in set(COLORS.values()):state['colour']=value['colour']
    for field in ['budget','max_width']:
        n=value.get(field)
        if isinstance(n,(int,float)) and not isinstance(n,bool) and 0<=n<=10000000:state[field]=n
    if isinstance(value.get('mattress'),str) and re.fullmatch(r'\d{2,3}x\d{2,3}',value['mattress']):state['mattress']=value['mattress']
    if isinstance(value.get('name_terms'), list):
        state['name_terms'] = [t for t in value['name_terms'][:8] if isinstance(t, str) and re.fullmatch(r'[a-z0-9]+', t)]
    if value.get('drawer_only') is True:state['drawer_only'] = True
    if value.get('sale') is True:state['sale']=True
    ids={p['id'] for p in items}
    if value.get('product_id') in ids:state['product_id']=value['product_id']
    if isinstance(value.get('last_ids'),list):state['last_ids']=[i for i in value['last_ids'][:6] if isinstance(i,str) and i in ids]
    return state

def result(text,state,reason,**extra):
    return {'id':None,'answer':text,'context':state,'method':'hybrid','reason':reason,
            'suggestions':['Плакари до 8000 денари','Колку чини доставата?','Контакт со продавач'],**extra}

def details(product,question,state):
    q=normalise(question)
    if any(word in q for word in ['cen','kolku chini','kolku e','kolku kosta']):
        prefix='од ' if product.get('price_is_from') else ''
        text=f"{product['name']}: {prefix}{product['price_mkd']:,.0f} ден. според зачуваната понуда."
    elif any(word in q for word in ['mater','shtof','stof','tkaen']):
        text='Материјалот зависи од конкретниот модел. Прочитајте го изворниот опис подолу или проверете со продавач за точен состав и дебелина.'
    elif any(word in q for word in ['boj','dekor','nijans']):
        attributes=product.get('attributes',[])
        values=[v for a in attributes if normalise(a['name']) in {'color','colour','boja'} for v in a['values']]
        text=('Опции наведени на страницата: '+', '.join(values)+'.') if values else 'За бојата погледнете го името, фотографијата и изворниот опис. За други варијанти контактирајте продавач.'
    else:
        width=product.get('external_width_cm')
        text=(f"Потврдена надворешна ширина: {width:g} см. " if width is not None else 'Нема проверена надворешна ширина во структурираниот запис. ')
        sizes=product.get('mattress_sizes',[])
        if sizes:text+='Димензии за душек: '+', '.join(sizes)+' см. '
        text+='Погледнете го изворниот опис за останатите мерки. Големината на душекот не е надворешна мерка на креветот.'
    if product.get('price_is_from'):
        text += ' Прикажаната цена е почетна; точната цена за избрана димензија или варијанта проверете ја на страницата на производот.'
    return result(text,state,'product_details',products=[product],source_excerpt=product.get('description',''),
                  suggestions=['Цена','Димензии','Материјал','Начини на плаќање'])

def showroom_reply(message,context=None):
    items=products();state=clean(context,items);q=normalise(message);tokens=set(q.split())
    if q in {'reset','novo','nov razgovor','pochni odnovo','pocni odnovo'}:
        return result('Здраво! Кажете ми каков мебел барате и до кој буџет.',{},'reset')
    if any(x in q for x in ['kontakt','prodavach','prodavac','chovek','covek','telefon']):
        return result('Можете да се јавите на +389 71 411 416 или да ја отворите контакт-страницата на Санлес. Разговорот не се испраќа автоматски.',state,'human_handoff',handoff=True)
    if any(x in q for x in ['vrata','skal','lift','vlez']):
        return result('За внесување низ врата, лифт или скали се потребни димензии на пакувањата и просторот. Немам доволно проверени податоци за да потврдам дека ќе собере. Проверете со продавач.',state,'access_check',handoff=True)
    if any(x in q for x in ['rabotno vreme','rabotite','rabotnoto vreme','vo nedela']) or q in {'kolku ke platam','kolku kje platam','kolku da platam'}:
        return result('Немам доволно потврдени податоци за ова прашање. Наведете конкретен производ или контактирајте продавач.',state,'clarification',handoff=True)
    blocked=['german','srbija','kosovo','albanija','bugarija','grcija','garanc','reklamac','otkaz','rati','paypal','kade e moj','kade mi e','zalih','prognoz','vremeto','utre','denes']
    if any(x in q for x in blocked):
        return result('За ова е потребна проверка со продавач. Немам пристап до лични нарачки, точна залиха или дополнителни услови за плаќање.',state,'scope_guard',handoff=True)
    focused=next((p for p in items if p['id']==state.get('product_id')),None)
    detail_query=any(x in q for x in ['dimenz','shirin','sirin','visin','dlaboch','dlaboc','mater','shtof','stof']) or q in {'cena','ceni','boja','kolku e','kolku chini','kolku cini','kazhi mi za ovoj proizvod','kazi mi za ovoj proizvod'}
    if detail_query and focused and not re.search(r'\d',q):return details(focused,message,state)
    if q in {'cena','dimenzии','dimenzии i materijal','boja','materijal','dimenzii'} and not focused:
        return result('Изберете „Прашај за овој“ на картичката на производот, за да знам за кој модел прашувате.',state,'clarification')
    # Service questions keep the selected product and filters.
    service=['dostav','ispor','transport','prevoz','montaz','sklop','pakuv','upatstv','shraf','sraf','plakjanje','plakanje','platam','kartic','gotovin','narach','narac']
    if any(x in q for x in service) or (('dushek' in q or 'dusek' in q) and any(x in q for x in ['vkluc','poseb','oddel','so krevet'])):
        answer=hybrid_faq(message);answer['context']=state;return answer
    categories={value for key,value in CATS.items() if any(t.startswith(key) for t in tokens)}
    if 'other' in categories:
        categories = {'other'}
    colours={value for key,value in COLORS.items() if key in tokens}
    raw=message.lower().replace(',','.')
    raw=re.sub(r'(\d)\.(?=\d{3}(?:\D|$))',r'\1',raw)
    # Match units directly so decimal widths survive normalisation.
    budget=re.search(r'(-?\d+(?:\.\d+)?)\s*(?:денари|ден|denars|denari|den|mkd)',raw)
    width=re.search(r'(-?\d+(?:\.\d+)?)\s*(?:см|cm|sm)',raw)
    size=re.search(r'\b(\d{2,3})\s*[xх×*]\s*(\d{2,3})\b',raw)
    if not budget and not width and not size:
        budget=re.search(r'(?:до|do|up to|under|буџет|budzet|budzhet)\s*(-?\d+(?:\.\d+)?)',raw)
    sale=any(x in q for x in ['popust','akcija','namalen'])
    # Keep model names instead of stopping at the category word.
    stop = set('sakam baram pokazhi pokazi preporachaj preporacaj imate dali li mi za na od do samo so i vo cena ceni kolku chini cini e den denari denars mkd cm sm budzet budzhet do show me find under up to only price white black grey bed beds wardrobe wardrobes cheap najdi najjevtin najjevtini naj евтини dimenzii shirina shirinata maks maksimum'.split())
    # Remove numbers already consumed as a budget or measurement.
    name_text = raw
    for match in [budget, width, size]:
        if match:
            name_text = name_text.replace(match.group(0), ' ')
    name_terms = [t for t in normalise(name_text).split()
                  if t not in stop and t not in COLORS
                  and not any(t.startswith(k) for k in CATS)
                  and not any(x in t for x in ['popust', 'akcija', 'namalen'])]
    if not categories and name_terms:
        named = [p for p in items if all(t in normalise(p['name']).split() for t in name_terms)]
        inferred = {p['category'] for p in named}
        if len(inferred) == 1:
            categories = inferred
    refine=bool(state.get('category')) and bool(colours or budget or width or size or sale)
    search=bool(categories or refine or sale or any(x in q for x in ['baram','pokazhi','pokazi','preporach','preporac']))
    if len(categories)>1 or len(colours)>1:
        return result('Изберете една категорија и една боја за ова пребарување.',state,'clarification')
    if search:
        if re.search(r'-\s*\d',message):return result('Внесете позитивен буџет или ширина.',state,'invalid_filter')
        if categories:
            category=next(iter(categories))
            if state.get('category')!=category:state={'category':category}
        if name_terms:
            if name_terms != state.get('name_terms'):
                state = {'category': state.get('category')}
            state['name_terms'] = name_terms
        elif categories:
            state.pop('name_terms', None)
        state.pop('product_id',None)
        if any(t.startswith(('fiok', 'drawer')) for t in tokens):state['drawer_only'] = True
        if colours:state['colour']=next(iter(colours))
        if budget:state['budget']=float(budget.group(1))
        if width:state['max_width']=float(width.group(1))
        if sale:state['sale']=True
        if size:
            if state.get('category')!='bed':return result('Овие две мерки дали се за душек? За надворешна ширина напишете, на пример, „до 100 см“.',state,'clarification')
            a,b=size.groups();state['mattress']=f'{min(int(a),int(b))}x{max(int(a),int(b))}'
        if not state.get('category'):
            return result('Која категорија ја барате: кревети, плакари, комоди, маси, бироа или наткасни?',state,'clarification')
        matches=[]
        for p in items:
            if p['category']!=state['category']:continue
            if state.get('drawer_only') and not any(t.startswith(('fiok', 'drawer')) for t in normalise(p['name']).split()):continue
            if not all(t in normalise(p['name']).split() for t in state.get('name_terms', [])):continue
            # A starting price cannot prove a chosen size fits the budget.
            if state.get('mattress') and 'budget' in state and p.get('price_is_from'):continue
            if state.get('colour') and state['colour'] not in p.get('colours',[p.get('colour')]):continue
            if 'budget' in state and p['price_mkd']>state['budget']:continue
            if 'max_width' in state and (p.get('external_width_cm') is None or p['external_width_cm']>state['max_width']):continue
            if state.get('sale') and not p.get('on_sale'):continue
            if state.get('mattress') and state['mattress'] not in p.get('mattress_sizes',[]):continue
            matches.append(p)
        matches.sort(key=lambda p:(p['price_mkd'],p['name']))
        state['last_ids']=[p['id'] for p in matches[:6]]
        if not matches:return result('Нема производ што ги исполнува сите зачувани филтри. Променете го буџетот или започнете ново пребарување. Непознати мерки не ги сметам за совпаѓање.',state,'no_matches',products=[])
        if len(matches) == 1:
            state['product_id'] = matches[0]['id']
        text=f'Најдов {len(matches)} производи според вашите филтри. Ги прикажувам најевтините {min(6,len(matches))}. Изберете производ за повеќе детали.'
        if any(p.get('price_is_from') for p in matches[:6]):
            text += ' Цените означени со „од“ се почетни и не ја потврдуваат цената за конкретна димензија.'
        if state.get('mattress') and 'budget' in state:
            text += ' Производи со непотврдена цена за избраната димензија се изоставени.'
        return result(text,state,'product_search',products=matches[:6],total_matches=len(matches),catalog=metadata(),suggestions=['само бел','до 100 см','Колку чини доставата?'])
    # Search model names in the catalog, without inventing a match.
    ignored={'za','na','mi','go','ja','ovoj','ovaa','sakam','imate','li','kazhi','kazi','proizvod','cena'}
    terms=[t for t in q.split() if len(t)>1 and t not in ignored]
    matched=[p for p in items if terms and all(t in normalise(p['name']) for t in terms)]
    if matched:
        state['last_ids']=[p['id'] for p in matched[:6]]
        if len(matched)==1:state['product_id']=matched[0]['id']
        return result('Ова се производите што одговараат на името. Изберете „Прашај за овој“ за цена или димензии.',state,'name_search',products=matched[:6])
    if colours and not state.get('category'):return result('За која категорија ја барате таа боја?',state,'clarification')
    answer=hybrid_faq(message);answer['context']=state;return answer
