"""Doku ön elemesi. Bulgular çalışma satırlarından ayrı tutulur."""
import ast
import json
import re
import time
import uuid
import warnings

import ad_tekrari
import araclar
import baglam
import benzer
import bicim
from bicim import pair
import cozum
import diyalog
import hesap
import inceleme
import islem_tekrari
import json_onarim
import kalite
import metin
import odeme
import ortak_metin
import sayi_eki
from islem import safe_filename
from veri import OUT, TMP, blank, describe, dump, get, parse, put, raw_issue, refresh_issues, scope, wrap

VERSION = '3.14'
TOOLS = {
    'yapi': ('Kayıt ve yanıt', 'Bozuk satır, boş soru, eksik yanıt ve ileti yapısı'),
    'tekrar': ('Tam tekrar', 'Dosya genelinde ilk eşleşen kaydın numarası'),
    'bicim': ('Metin biçimi', 'Bağlam içinde tırnak, kesme, parantez ve kod bloğu'),
    'sayi_eki': ('Sayı ekleri', 'Okunuşa göre ek, kaynaştırma, kesme ve sıra sayıları'),
    'odeme': ('Ödeme yeterliliği', 'Bilinen ürün tutarı, eksik bilgi, ödeme açığı ve para üstü'),
    'hesap': ('Sonuç doğrulama', 'Birimli ve etiketli hesaplar, çok turlu açıklamalar, mantık, algoritmalar ve Python'),
    'json': ('JSON yanıtı', 'Yalnızca JSON, kod bloğu, değerlerin korunması ve onarım açıklamaları'),
    'python': ('Python denetimi', 'Sözdizimi ve tanınan işlevlerle örnek testlerin çalıştırılmadan karşılaştırılması'),
    'arac': ('Araç çağrıları', 'Araç adı, parametre şeması ve sonuç eşleşmesi'),
    'cagri_tekrari': ('Aynı araç girdileri', 'Tarama kapsamında aynı sırada aynı işlev ve parametreleri kullanan kayıtları karşılaştırır'),
    'temizlik': ('Türkçe metin temizliği', 'Bitişik sözcükler, tekrarlar, yarım cümleler ve site kalıntıları'),
    'baglam': ('Bağlam–yanıt uyumu', 'Kaynakta bulunamayan sayı, tarih, birim ve özel adlar'),
    'ad_tekrari': ('Kişi adından bağımsız tekrar', 'Sayısal sorularda yalnızca kişi adı değişen soru ve yanıt grupları'),
    'islem_tekrari': ('Aynı işlem ve girdiler', 'Adlar, ürünler veya anlatım değişse de aynı verilerle aynı işlemi isteyen sorular'),
    'benzer': ('Benzer kayıt tespiti', 'Yakın metinler, farklı yanıtlar ve korunacak bağlam çiftleri'),
    **ortak_metin.TOOLS,
    'dil': ('Dil tutarlılığı', 'Türkçe metinde beklenmeyen dil geçişleri ve bozuk karakterler'),
}
LABELS = {'gecti':'Geçti','incele':'İncele','ayir':'Öncelikli incele','atla':'Uygulanmadı'}
MATCH_TOOLS = {'tekrar','cagri_tekrari','benzer','ad_tekrari','islem_tekrari',*ortak_metin.TOOLS}
QUESTIONS = ('soru','question','prompt','instruction')
ANSWERS = ('yanıt','yanit','cevap','answer','response','output','completion')
ONLY_JSON = re.compile(r'\b(?:(?:yalnızca|sadece|only)\s+(?:düzeltilmiş\s+|onarılmış\s+)?json\b|json only\b)',re.I)
JSON_CONVERSION = re.compile(r"^Bu (?:CSV|YAML)\b[^\n]{0,180}\bJSON\b[^\n]{0,180}\bYalnızca sonucu yaz\b",re.I)


def structure(d):
    if not d or list(d)==['$'] and blank(d['$']):
        return 'ayir','Kayıt boş.'
    if 'messages' in d:
        msgs = d['messages']
        if not isinstance(msgs,list) or not msgs:
            return 'ayir','messages boş veya liste değil.'
        for i,msg in enumerate(msgs,1):
            if not isinstance(msg,dict) or not isinstance(msg.get('role'),str) or not msg['role'].strip():
                return 'ayir',f'{i}. ileti nesnesi veya rolü eksik.'
            if msg['role'] in ('user','assistant') and blank(msg.get('content')):
                if msg['role']=='assistant' and (msg.get('tool_calls') or msg.get('function_call')):
                    continue
                return 'ayir',f'{i}. iletide {"soru" if msg["role"]=="user" else "yanıt"} boş.'
        if not any(m['role']=='user' for m in msgs):
            return 'incele','Kullanıcı iletisi bulunamadı.'
        if not any(m['role']=='assistant' for m in msgs) or msgs[-1]['role']=='user':
            return 'ayir','Kullanıcının son iletisine yanıt yok.'
        pairs = diyalog.turns(d)
        if pairs is not None and (not pairs or d.get('num_turns',len(pairs))!=len(pairs)):
            return 'incele','Kullanıcı ve asistan sırası veya num_turns değeri tutarsız.'
        return 'gecti','Kullanıcı iletisi ve asistan yanıtı veya çağrısı mevcut.'
    q,a = pair(d)
    if any(k in d for k in QUESTIONS) and blank(q):
        return 'ayir','Soru alanı boş.'
    if not (d.get('tool_calls') or d.get('function_call')):
        if any(k in d for k in ANSWERS) and blank(a):
            return 'ayir','Yanıt alanı boş.'
        if any(k in d for k in QUESTIONS) and blank(a):
            return 'incele','Soru var, tanınan yanıt alanı bulunamadı.'
    return 'gecti','Kayıt okunabildi ve tanınan alanlarda boşluk bulunmadı.'


def formatting(d,q,a,err):
    if isinstance(a,str) and a.count('```')%2:
        return 'incele','Yanıttaki Markdown kod bloğu kapanmamış olabilir.'
    err=err or raw_issue(d)
    if err:
        return bicim.kontrol(d,q,a,err)
    return 'gecti','Parantez veya tırnak uyarısı yok.'


def json_answer(q,a):
    request=json_onarim.istek(q)
    if request:
        return json_onarim.kontrol(request,a)
    only = isinstance(q,str) and (ONLY_JSON.search(q) or JSON_CONVERSION.search(q))
    if only and (a is None or a==''):
        return 'incele','Yalnızca JSON istendi ancak yanıt eksik.'
    if not isinstance(a,str) and not (only and isinstance(a,(list,dict))):
        return None
    s = a.strip() if isinstance(a,str) else dump(a)
    fenced = s.lower().startswith('```json')
    if not (only or fenced):
        return None
    if fenced:
        block=json_onarim.BLOK.fullmatch(s.replace('\r\n','\n'))
        if not block or block[2]:
            return 'incele','JSON kod bloğu eksik veya tek bloğun dışında metin var.'
        s=block[1]
    try:
        obj = parse(s)
    except (ValueError,RecursionError) as e:
        return 'incele',f'Yanıt tek bir geçerli JSON olarak okunamadı. {e}'
    if only and q.startswith('Metindeki bilgileri name (metin), age (tam sayı), city (metin), occupation (metin) ve languages'):
        types = dict(name=str, age=int, city=str, occupation=str, languages=list)
        if not isinstance(obj,dict) or obj.keys()!=types.keys():
            return 'ayir','İstenen beş JSON alanı eşleşmiyor.'
        for key,kind in types.items():
            if type(obj[key]) is not kind:
                return 'ayir',f'{key} alanı istenen türde değil.'
        languages = obj['languages']
        if not all(isinstance(lang,str) for lang in languages) or languages != sorted(languages):
            return 'incele','languages alfabetik sıralı bir metin listesi olmalı.'
        source = re.search(r"Metin: (\w+), (\w+)'\w+ yaşayan (\d{1,3}) yaşında bir (\w+)\. "
                           r"\1 şu dilleri konuşuyor: ([\w, ]+)\.$",q)
        if source:
            expected = dict(name=source[1],city=source[2],age=int(source[3]),occupation=source[4],
                            languages=sorted(source[5].split(', ')))
            different = [key for key in expected if expected[key]!=obj[key]]
            if different:
                return 'ayir','Metinle eşleşmeyen JSON alanları · '+', '.join(different)
    if only and fenced:
        return 'incele','JSON içeriği geçerli. Yalnızca JSON istendiği halde yanıt Markdown kod bloğunda.'
    return 'gecti','JSON ayrıştırıldı. Yinelenen anahtar bulunmadı.'


def python_answer(a,q=None):
    if isinstance(q,str) and 'Python fonksiyonu yazın' in q:
        # Python denetimi tek başına seçildiğinde de işlevin yapısını karşılaştır.
        result = cozum.check(q,a)
        if result:
            return result
        return 'incele','Bu Python işlevi için statik doğrulama kalıbı bulunamadı. Kod çalıştırılmadı.'
    if not isinstance(a,str) or '```' not in a:
        return None
    n = 0
    for block in a.split('```')[1::2]:
        lang, _, code = block.partition('\n')
        if lang.strip().lower() not in ('python','py','python3'):
            continue
        n += 1
        if not code.strip() or len(code)>65536 or n>20 or code.count('\n')>2000:
            return 'incele','Kod bloğu boş veya sözdizimi tarama sınırını aşıyor.'
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore',SyntaxWarning)
                ast.parse(code)
        except SyntaxError as e:
            return 'incele', f'{n}. Python bloğu, {e.lineno}. satır · {e.msg}'
        except (ValueError, RecursionError, OverflowError):
            return 'incele','Python bloğu ayrıştırılamadı.'
    if n:
        return 'gecti',f'{n} Python bloğu ayrıştırıldı. Kod çalıştırılmadı.'


def digest(d):
    clean = kalite.input_data(d,'puan',[])
    if 'messages' in clean:
        # Aynı sohbet farklı araç tanımları ile farklı eğitim örnekleridir.
        clean = {'sohbet':{k:clean[k] for k in ('messages','tools','functions','tool_calls','function_call') if k in clean}}
    return kalite.fingerprint(clean)


def inspect(d, err, enabled, duplicate=None,similar=None,name_match=None,overlap=None,operation=None,
            call_index=None, row=None):
    results = {}
    calls = 0
    if err and err.startswith('JSON ·'):
        # Geçersiz JSON'un içeriği normal bir kayıt gibi sınanamaz.
        return dict(durum='ayir',kontroller={'yapi':dict(durum='ayir',gerekce=err[:400])},cagri=0)
    q,a = pair(d)
    pairs = diyalog.turns(d)
    collected = [] if 'cagri_tekrari' in enabled else None
    tool_result = araclar.check(d,collected) if collected is not None or 'arac' in enabled else None
    order=odeme.purchase(q) if 'odeme' in enabled else None
    prose=metin.check(d,q,a,enabled) if 'temizlik' in enabled or 'dil' in enabled else {}
    for key in enabled:
        if key == 'yapi':
            result = structure(d)
        elif key == 'tekrar':
            result = ('ayir',f'Aynı içerik ilk olarak #{duplicate} kaydında geçiyor.') if duplicate else ('gecti','Önceki kayıtlarda aynı içerik yok.')
        elif key == 'bicim':
            result = formatting(d,q,a,err)
        elif key == 'sayi_eki':
            result = sayi_eki.check(d,q,a)
        elif key == 'odeme':
            result=diyalog.per_turn(pairs,diyalog.payment) if pairs else odeme.check(order,a)
        elif key == 'ad_tekrari':
            result=name_match
        elif key == 'islem_tekrari':
            result=operation
        elif key == 'hesap':
            required = d.get('category') in cozum.TEMPLATES
            if pairs is not None:
                result = diyalog.check(pairs,required,'odeme' in enabled)
            else:
                result = None if order else diyalog.single(q,a,required)
        elif key == 'json':
            result = diyalog.per_turn(pairs,json_answer) if pairs else json_answer(q,a)
        elif key == 'python':
            calc = results.get('hesap',{})
            if calc.get('yontem')=='statik_ast':
                # İki araç birlikte seçildiğinde aynı kodu yeniden ayrıştırma.
                result = calc['durum'],calc['gerekce']
            else:
                result = diyalog.per_turn(pairs,lambda t,v:python_answer(v,t)) if pairs else python_answer(a,q)
        elif key == 'arac':
            result = tool_result
            if result:
                calls = result[2]
        elif key == 'cagri_tekrari':
            if not collected or call_index is None or tool_result[0]=='ayir' or len(collected)!=tool_result[2]:
                continue
            sig = kalite.fingerprint({'calls':collected})
            ref = call_index.setdefault(sig,row)
            result = (('incele',f'#{ref} ile araç adları, sırası ve girdileri aynı.',
                       dict(eslesen=ref,oneri='İki isteği ve araç tanımlarını karşılaştırın. Farklı becerileri koruyun.'))
                      if ref!=row else ('gecti','Bu çağrı dizisinin kapsamda önceki eşleşmesi yok.'))
        elif key in ('temizlik','dil'):
            result=prose.get(key)
        elif key=='baglam':
            result=diyalog.context(d,pairs) if pairs else baglam.check(d,q,a)
        elif key=='benzer':
            result=similar
        elif key in ortak_metin.TOOLS:
            result=overlap.get(key) if overlap else None
        if result:
            results[key] = dict(durum=result[0],gerekce=result[1][:500])
            if key=='tekrar' and duplicate:
                results[key].update(eslesen=duplicate,oneri='İki kaydı birlikte değerlendirin.')
            if key!='arac' and len(result)==3:
                results[key].update(result[2])
    states = {x['durum'] for x in results.values()}
    state = next((s for s in ('ayir','incele','gecti') if s in states),'atla')
    return dict(durum=state,kontroller=results,cagri=calls)


def scan(c,p,m,progress):
    selected = p.get('checks',list(TOOLS))
    if not isinstance(selected,list) or not selected or any(k not in TOOLS for k in selected):
        raise ValueError('En az bir geçerli araç seçin.')
    enabled = [k for k in TOOLS if k in selected]
    sql,n = scope(c,p,m)
    if not n:
        raise ValueError('Kapsamda kayıt yok.')
    start = time.monotonic()
    solution_ids = {}
    stats = dict(id=uuid.uuid4().hex[:12],version=VERSION,scope=p.get('scope','all'),checks=enabled,total=0,solutions={},
                 counts=dict.fromkeys(LABELS,0),calls=0,
                 tools={k:dict.fromkeys(LABELS,0) for k in TOOLS})
    if 'bicim' in enabled:
        stats['formatting']=dict(exception_records=0)
    if 'json' in enabled:
        stats['json_repairs']=dict(items=0,groups={
            'json_aciklamali':dict(name='JSON bloğu ve açıklama',total=0,passed=0),
            'json_sade':dict(name='Yalnızca düzeltilmiş JSON',total=0,passed=0)})
    if 'sayi_eki' in enabled:
        stats['suffixes']=dict(checked=0,issues=0,exceptions=0,exception_records=0,fields={
            tag:dict(name=field,records=0,issues=0) for field,tag in sayi_eki.ALANLAR.items()})
    # Tek işlem içinde yenileme. İptal veya hatada önceki rapor korunur.
    c.execute('CREATE TABLE IF NOT EXISTS eleme (r INTEGER PRIMARY KEY, state TEXT, flags TEXT, report TEXT)')
    c.execute('DELETE FROM eleme')
    full = stats['scope']=='all'
    if full and 'bicim' in enabled:
        refresh_issues(c,m)
    matches={}
    call_index={}
    match_rows=0
    closable=0
    name_matches={}
    operations={}
    operation_ids={}
    seen_operations=set()
    seen_groups=set()
    if 'ad_tekrari' in enabled:
        name_matches=ad_tekrari.build(c.execute('SELECT r,body,err FROM rows ORDER BY r'),pair,progress,m['count'])
        stats['name_groups']=dict(groups=0,members=0,extra=0)
    if 'islem_tekrari' in enabled:
        operations=islem_tekrari.build(c.execute('SELECT r,body,err FROM rows ORDER BY r'),pair,progress,m['count'])
        stats['operation_groups']=dict(groups=0,members=0,extra=0,kinds={})
    if 'odeme' in enabled:
        stats['payments']=dict(acik=0,esit=0,kalan=0,eksik_bilgi=0)
    group_ids={}
    overlap=None
    if any(k in enabled for k in ortak_metin.TOOLS):
        overlap=ortak_metin.build(c.execute('SELECT r,body,err FROM rows ORDER BY r'),
                                  pair,enabled,progress,m['count'])
        stats['overlap']={k:dict(members=0,links=0,limited=k in overlap.limited)
                          for k in overlap.items}
    if overlap or any(k in enabled for k in ('temizlik','dil','baglam','benzer')):
        stats['text_groups']={}
    if 'benzer' in enabled:
        matches=benzer.build(c.execute('SELECT r,body,err FROM rows ORDER BY r'),pair,progress,m['count'])
    if 'tekrar' in enabled:
        c.execute('CREATE TEMP TABLE ilk (hash BLOB PRIMARY KEY, r INTEGER) WITHOUT ROWID')
        if not full:
            for i,(r,body,err) in enumerate(c.execute('SELECT * FROM rows ORDER BY r'),1):
                if not (err and err.startswith('JSON ·')):
                    c.execute('INSERT OR IGNORE INTO ilk VALUES(?,?)',(digest(wrap(json.loads(body))),r))
                if i%512==0:
                    progress(i,m['count'],'Tekrarlar aranıyor')
    for i,(r,body,err) in enumerate(c.execute(sql),1):
        d = wrap(json.loads(body))
        first = None
        if 'tekrar' in enabled and not (err and err.startswith('JSON ·')):
            key = digest(d)
            if full:
                c.execute('INSERT OR IGNORE INTO ilk VALUES(?,?)',(key,r))
            first = c.execute('SELECT r FROM ilk WHERE hash=?',(key,)).fetchone()[0]
        similar=benzer.check(d,*pair(d),matches.get(r)) if 'benzer' in enabled else None
        related={k:overlap.result(k,r) for k in overlap.items} if overlap else None
        report = inspect(d,err,enabled,first if first!=r else None,similar,name_matches.get(r),
                         overlap=related,operation=operations.get(r),call_index=call_index,row=r)
        state = report['durum']
        stats['counts'][state] += 1
        stats['total'] += 1
        stats['calls'] += report['cagri']
        flags = []
        for key,check in report['kontroller'].items():
            stats['tools'][key][check['durum']] += 1
            if key=='ad_tekrari' and 'grup' in check:
                seen_groups.add(check['grup'])
                g=stats['name_groups']
                g['groups']=len(seen_groups)
                g['members']+=1
                g['extra']+=int(not check['ilk'])
                flags.extend(('ad_grubu','adgrup_'+str(check['grup'])))
            if key=='islem_tekrari' and 'grup' in check:
                g=stats['operation_groups']
                tag=operation_ids.setdefault(check['islem'],'islemtur_'+str(len(operation_ids)))
                kind=g['kinds'].setdefault(tag,dict(name=check['islem'],groups=0,members=0,extra=0))
                for totals in (g,kind):
                    totals['groups']+=int(check['grup'] not in seen_operations)
                    totals['members']+=1
                    totals['extra']+=int(not check['ilk'])
                seen_operations.add(check['grup'])
                flags.extend(('islem_grubu','islemgrup_'+str(check['grup']),tag))
            if key=='odeme' and 'sinif' in check:
                stats['payments'][check['sinif']]+=1
                flags.append('odeme_'+check['sinif'])
                if check['eksik_bilgi']:
                    stats['payments']['eksik_bilgi']+=1
                    flags.append('odeme_eksik_bilgi')
            if key in ortak_metin.TOOLS and check.get('adet'):
                info=stats['overlap'][key]
                info['members']+=1
                info['links']+=check['adet']
                flags.append(key+'_es')
            if key in ortak_metin.TOOLS or key in ('temizlik','baglam','dil','benzer'):
                kinds=[item['tur'] for item in check.get('bulgular',[])]
                kinds.extend(check.get('turler',[]))
                if key=='baglam' and check.get('istisnalar'):
                    kinds.append('Bağlamda karşılığı bulunanlar')
                if key=='benzer' and check.get('tur'):
                    kinds.append(benzer.LABELS[check['tur']])
                for kind in dict.fromkeys(kinds):
                    tag=group_ids.setdefault((key,kind),'metin'+str(len(group_ids)))
                    group=stats['text_groups'].setdefault(tag,dict(name=kind,tool=key,total=0,flagged=0))
                    group['total']+=1
                    group['flagged']+=int(kind in check['uyarilar'] if 'uyarilar' in check else check['durum']=='incele')
                    flags.append(tag)
            if key=='bicim' and check.get('istisnalar'):
                stats['formatting']['exception_records']+=1
                flags.append('bicim_istisna')
            if key=='json' and check.get('onarim'):
                tag='json_'+check['onarim']
                repairs=stats['json_repairs']
                repairs['items']+=check.get('dogrulanan_madde',0)
                group=repairs['groups'][tag]
                group['total']+=1
                group['passed']+=int(check['durum']=='gecti')
                flags.append(tag)
            if key=='sayi_eki':
                totals=stats['suffixes']
                totals['checked']+=check['denetlenen']
                totals['issues']+=len(check['bulgular'])
                if check.get('istisnalar'):
                    totals['exceptions']+=len(check['istisnalar'])
                    totals['exception_records']+=1
                    flags.append('ek_istisna')
                seen=set()
                for issue in check['bulgular']:
                    tag=sayi_eki.ALANLAR[issue['alan']]
                    totals['fields'][tag]['issues']+=1
                    if tag not in seen:
                        totals['fields'][tag]['records']+=1
                        flags.append(tag)
                        seen.add(tag)
            if key=='hesap' and 'turlar' in check:
                dialogs=stats.setdefault('dialogs',dict(records=0,turns=0,followups=0,flagged=0))
                dialogs['records']+=1
                dialogs['turns']+=len(check['turlar'])
                dialogs['followups']+=sum('dayanak' in t for t in check['turlar'])
                dialogs['flagged']+=int(check['durum']!='gecti')
                flags.append('diyalog')
            if key=='hesap' and 'cozuldu' in check:
                name=check.get('sablon','Çözülemeyen soru')
                tag=solution_ids.setdefault(name,'sol'+str(len(solution_ids)))
                group=stats['solutions'].setdefault(tag,dict(name=name,solved=check['cozuldu'],total=0,flagged=0))
                group['total']+=1
                group['flagged']+=int(check['durum']!='gecti')
                flags.append(tag)
            if check['durum'] in ('ayir','incele'):
                flags.append(key)
            if key=='arac' and check['durum']=='atla':
                flags.append('cagrisiz')
        match_rows += int(bool(MATCH_TOOLS.intersection(flags)))
        report['satir'] = r
        report['karar'] = None
        if 'bicim' in flags:
            fix = inceleme.closure(d,report)
            if fix:
                report['kapatma'] = fix
                closable += 1
        if 'id' in d:
            report['id'] = d['id']
        c.execute('INSERT INTO eleme VALUES(?,?,?,?)',(r,state,','.join(flags),dump(report)))
        if i%256==0:
            progress(i,n,'Ön eleme yapılıyor')
    if not stats['total']:
        raise ValueError('Kapsamda kayıt bulunamadı.')
    if full:
        for info in stats.get('overlap',{}).values():
            # Tam dosyada aynı ilişkinin iki yönü de sayıldı.
            info['pairs']=info['links']//2
    flagged = stats['counts']['incele'] + stats['counts']['ayir']
    stats['review'] = dict(flagged=flagged,percent=round(100*flagged/stats['total'],3),
                           matches=match_rows,match_percent=round(100*match_rows/stats['total'],3),
                           closable=closable)
    stats['seconds'] = round(time.monotonic()-start,2)
    if (get(c,'filter') or {}).get('eleme'):
        c.execute('DELETE FROM hits')
        c.execute("DELETE FROM info WHERE k='filter'")
    put(c,'eleme',stats)
    return stats


def use_report(c,p,m,progress):
    stats = get(c,'eleme')
    if not stats or stats['id']!=p.get('reportId'):
        raise ValueError('Ön eleme sonuçları değişti. Görünümü yenileyin.')
    if p.get('action')=='screen_export':
        name = safe_filename(m['name'].rsplit('.',1)[0]+'_on_eleme')+'.jsonl'
        dest = TMP/(p['job']+'.part')
        with dest.open('w',encoding='utf-8', newline='') as f:
            for i,(line,) in enumerate(c.execute('SELECT report FROM eleme ORDER BY r'),1):
                f.write(line+'\n')
                if i%512==0:
                    progress(i,stats['total'],'Rapor yazılıyor')
        dest.replace(OUT/name)
        return dict(file=name,path=str(OUT/name),count=stats['total'])
    key = p.get('key')
    if key in LABELS:
        where, param, label = 'state=?', key, LABELS[key]
    elif key in TOOLS or key=='cagrisiz':
        label = 'Çağrısız yanıt' if key=='cagrisiz' else TOOLS[key][0]
        where, param = "instr(','||flags||',',?)>0", ','+key+','
    elif isinstance(key,str) and key.endswith('_es') and key[:-3] in stats.get('overlap',{}):
        label = TOOLS[key[:-3]][0]+' · Eşleşen kayıtlar'
        where, param = "instr(','||flags||',',?)>0", ','+key+','
    elif key=='diyalog' and stats.get('dialogs'):
        label='Çok turlu sonuç doğrulama'
        where, param = "instr(','||flags||',',?)>0", ',diyalog,'
    elif 'operation_groups' in stats and key=='islem_grubu':
        label='Aynı işlem ve girdiler · Tüm üyeler'
        where, param = "instr(','||flags||',',?)>0", ',islem_grubu,'
    elif 'operation_groups' in stats and re.fullmatch(r'islemgrup_[1-9]\d{0,18}',str(key)):
        label='İşlem grubu #'+key.split('_')[1]
        where, param = "instr(','||flags||',',?)>0", ','+key+','
    elif key in stats.get('operation_groups',{}).get('kinds',{}):
        label='Aynı işlem ve girdiler · '+stats['operation_groups']['kinds'][key]['name']
        where, param = "instr(','||flags||',',?)>0", ','+key+','
    elif key=='ad_grubu' and 'name_groups' in stats:
        label='Kişi adı değişen tüm grup üyeleri'
        where, param = "instr(','||flags||',',?)>0", ',ad_grubu,'
    elif 'name_groups' in stats and re.fullmatch(r'adgrup_[1-9]\d{0,18}',str(key)):
        label='Kişi adı değişen grup #'+key[7:]
        where, param = "instr(','||flags||',',?)>0", ','+key+','
    elif isinstance(key,str) and key.startswith('odeme_') and key[6:] in stats.get('payments',{}):
        label='Ödeme · '+dict(acik='Açık',esit='Tam eşit',kalan='Bilinen tutarı aşıyor',eksik_bilgi='Eksik bilgi')[key[6:]]
        where, param = "instr(','||flags||',',?)>0", ','+key+','
    elif key in stats.get('text_groups',{}):
        group=stats['text_groups'][key]
        label=TOOLS[group['tool']][0]+' · '+group['name']
        where, param = "instr(','||flags||',',?)>0", ','+key+','
    elif key in stats.get('solutions',{}):
        label = stats['solutions'][key]['name']
        where, param = "instr(','||flags||',',?)>0", ','+key+','
    elif key in stats.get('json_repairs',{}).get('groups',{}):
        label = stats['json_repairs']['groups'][key]['name']
        where, param = "instr(','||flags||',',?)>0", ','+key+','
    elif key=='bicim_istisna' and stats.get('formatting',{}).get('exception_records'):
        label = 'Metin biçimi · Bağlam istisnaları'
        where, param = "instr(','||flags||',',?)>0", ','+key+','
    elif key=='ek_istisna' and stats.get('suffixes',{}).get('exception_records'):
        label = 'Sayı ekleri · Okunuş istisnaları'
        where, param = "instr(','||flags||',',?)>0", ','+key+','
    elif key in stats.get('suffixes',{}).get('fields',{}):
        label = 'Sayı ekleri · '+stats['suffixes']['fields'][key]['name']
        where, param = "instr(','||flags||',',?)>0", ','+key+','
    else:
        raise ValueError('Bilinmeyen ön eleme filtresi.')
    c.execute('DELETE FROM hits')
    c.execute('INSERT INTO hits(r) SELECT r FROM eleme WHERE '+where+' ORDER BY r',(param,))
    count = c.execute('SELECT count(*) FROM hits').fetchone()[0]
    put(c,'filter',dict(id=uuid.uuid4().hex[:12],count=count,eleme=label,rules=[]))
    return describe(c)
