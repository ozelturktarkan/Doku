"""Sıralı kullanıcı ve asistan iletilerinde tur bazında sonuç doğrulama."""
import re

import cozum
import baglam
import metin
from cozum import takip, sohbet
from cozum.ortak import Result
import hesap
import odeme

# Raporun ve çözüm maliyetinin tek bir kayıtla sınırsız büyümesini önle.
MAX_TURNS = 64
STATES = ('ayir','incele','gecti','atla')


def turns(d):
    """Araç çağrısı ile metin yanıtını karıştırma. Başta sistem iletisi olabilir."""
    msgs = d.get('messages')
    if not isinstance(msgs,list) or len(msgs)<3:
        return None
    if any(not isinstance(m,dict) or m.get('role') in ('tool','function') or
           m.get('tool_calls') or m.get('function_call') for m in msgs):
        return None
    if sum(m.get('role')=='user' for m in msgs)<2:
        return None
    start = 0
    while start<len(msgs) and msgs[start].get('role') in ('system','developer'):
        start += 1
    pairs = []
    for j in range(start,len(msgs),2):
        if (msgs[j].get('role')!='user' or j+1>=len(msgs)
                or msgs[j+1].get('role')!='assistant'):
            return []
        pairs.append((msgs[j].get('content'),msgs[j+1].get('content')))
    return pairs


def single(q,a,required):
    result = cozum.check(q,a) or hesap.check(q,a)
    if result is None and required:
        return 'incele','Bu soru kalıbı çözülemedi. Sonuç doğrulanmadı.',{'cozuldu':False}
    return result


def reference(q):
    """Takip için yalnızca soruyu çöz. Önceki yanıtı doğru kabul etme."""
    sol = cozum.solve(q)
    if sol:
        return sol
    if not isinstance(q,str) or len(q)>256:
        return
    match = re.fullmatch(r'(-?\d{1,12})\s*([+*×÷/−-])\s*(-?\d{1,12})\s*(?:kaç(?:tır| eder)?|=)?\s*\??',q.strip(),re.I)
    if match:
        value = hesap.beklenen(q.strip())[1]
        return Result('Dört işlem',str(value),'',inputs=(int(match[1]),match[2],int(match[3]),value))


def check(pairs,required,separate_payments=False):
    if not pairs:
        return 'incele','Soru ve yanıtlar tur sırasıyla eşleştirilemedi.',{'cozuldu':False}
    if len(pairs)>MAX_TURNS:
        return 'incele',f'{MAX_TURNS} tur sınırı aşıldı. Tüm sohbet doğrulanmadı.',{'cozuldu':False}
    custom = sohbet.check(pairs)
    if custom is not None:
        return custom
    reports = []
    base = None
    for n,(q,a) in enumerate(pairs,1):
        entry = {'tur':n}
        if separate_payments and odeme.purchase(q):
            base = None
            reports.append(dict(tur=n,durum='atla',gerekce='Ödeme denetiminde incelendi.'))
            continue
        result = single(q,a,False)
        if result:
            # Bağımsız soruyla başlayan tur, eski çözümü devralmaz.
            sol = reference(q) if result[0]=='gecti' else None
            base = (n,q,sol) if sol else None
            if sol:
                entry.update(sablon=sol.name,beklenen=sol.expected[:600])
                if sol.name in takip.RULES and isinstance(a,str):
                    try:
                        entry['esitlik'] = len(takip.equations(a.replace('−','-')))
                    except (ValueError,ArithmeticError):
                        result = ('incele','Ara adımlarda doğrulanamayan bir eşitlik var.',*result[2:])
                        base = None
        elif base:
            start,question,solution = base
            entry.update(dayanak=start,sablon=solution.name)
            result = takip.check(question,solution,q,a,str(pairs[n-2][1]))
            if not result:
                result = 'incele','Bu takip sorusu önceki çözümle doğrulanamadı.'
            # Yeni koşulları sonraki serbest açıklamaya eski soru gibi aktarma.
            if result[0]!='gecti' or solution.name=='Oranla paylaşım':
                base = None
        elif required:
            result = 'incele','Bu tur için bağımsız çözüm veya doğrulanmış bağlam yok.'
        else:
            result = 'atla','Uygulanabilir hesap bulunamadı.'
        entry.update(durum=result[0],gerekce=result[1][:400])
        if len(result)==3:
            entry.update(result[2])
        reports.append(entry)
    state = min((r['durum'] for r in reports),key=STATES.index)
    if state=='atla':
        return None
    counts = sum(r['durum']=='gecti' for r in reports)
    why = f'{len(pairs)} turdan {counts} tanesi doğrulandı.'
    if state!='gecti':
        bad = next(r for r in reports if r['durum']==state)
        why += f" {bad['tur']}. tur · {bad['gerekce']}"
    return state,why,dict(turlar=reports)


def per_turn(pairs,fn):
    """Kod ve JSON gibi yanıt biçimlerini bütün uygulanabilir turlarda sına."""
    if len(pairs)>MAX_TURNS:
        return 'incele','Doğrulama için tur sınırı aşıldı.'
    checked = []
    for i,(q,a) in enumerate(pairs,1):
        result = fn(q,a)
        if result:
            checked.append((i,result))
    if checked:
        i,result = min(checked,key=lambda x:STATES.index(x[1][0]))
        return result[0],f'{i}. tur · {result[1]}',*result[2:]


def payment(q,a):
    order = odeme.purchase(q)
    if order:
        return odeme.check(order,a)


def context(d,pairs):
    """Kullanıcının son verdiği kaynağı taşı. Üretilen yanıtı kaynak olarak kullanma."""
    if len(pairs)>MAX_TURNS:
        return 'incele','Bağlam denetimi için tur sınırı aşıldı.'
    source = metin.context(d,'')[0]
    offset = len(d['messages'])-2*len(pairs)
    results = []
    for i,(q,a) in enumerate(pairs,1):
        supplied,question,_,_ = metin.context({},q)
        if supplied is not None:
            source = supplied
        elif isinstance(q,str) and re.match(r'(?i)^(?:yeni (?:konu|soru)|konuyu değiştir|başka bir konu)\b',q):
            source = None
        if source is None:
            continue
        row = dict(context=source,subcategory=d.get('subcategory'))
        result = baglam.check(row,question,a)
        if result:
            info = result[2]
            for item in info.get('bulgular',[]):
                item['ileti'] = offset+2*i
            results.append((i,result))
    if results:
        findings = [b for _,r in results for b in r[2].get('bulgular',[])]
        exceptions = [b for _,r in results for b in r[2].get('istisnalar',[])]
        return metin.verdict(findings[:8],f'{len(results)} turda kaynak uyuşmazlığı bulunmadı.',
                             incelenen=sum(r[2]['incelenen'] for _,r in results),
                             istisnalar=exceptions[:12])
