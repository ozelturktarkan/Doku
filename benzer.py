"""Dosya içinde benzer soru-cevapları bulur. Kararlar silme işlemi değildir."""
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import blake2b
from heapq import nsmallest
from zlib import crc32
import json
import re

from metin import lower, context
from veri import wrap

LABELS={'cift':'Aynı soru, farklı bağlam', 'cevap':'Aynı soru, farklı yanıt',
        'yakin':'Çok benzer kayıt', 'sablon':'Benzer şablon','varyant':'Eğitim varyantı'}
VARIABLE=re.compile(r'\d+(?:[.,]\d+)*|[+−\-*/×÷=<>∧∨⊕→¬%]|(?<!\w)(?:doğru|yanlış|true|false)(?!\w)')
SPACE=re.compile(r'\s+')
PUNCT=re.compile(r'[?!.,;:]+$')
TOKEN=re.compile(r"\w+|[+−=*%<>/-]")
PREMISES=re.compile(r'^öncüller: (.+?) sonuç: (.+?) bu sonuç öncüllerden ')
CODE=re.compile(r'```python\b(.*?)```')


def different_inputs(q,other):
    if VARIABLE.findall(q)!=VARIABLE.findall(other):
        return 'Değerler veya işlem işaretleri farklı.'
    first,second=PREMISES.search(q),PREMISES.search(other)
    if first and second and first.groups()!=second.groups():
        return 'Kıyasın öncülleri veya sonuç önermesi farklı.'
    if CODE.findall(q)!=CODE.findall(other):
        return 'Sorulardaki Python kodu veya girdisi farklı.'
    return None


def normalize(text):
    return PUNCT.sub('',SPACE.sub(' ',lower(text)).strip()).rstrip()


def variant(q,a,other,reply,source,previous,same_response):
    """Yakınlığı açıkla, yalnızca iki tarafta da tutarlı değişiklikleri ayır."""
    left,right=q.split(),other.split()
    if same_response and a.startswith('<tool_call>') and a.endswith('</tool_call>'):
        if len(set(left)^set(right))>=3 and len(left)>=8 and len(right)>=8:
            return 'Aynı araç ve girdiler için soru farklı biçimde ifade edilmiş.'
    if len(left)!=len(right) or not re.search(r'\d',q):
        return
    diff=[(x,y)for x,y in zip(left,right)if x!=y]
    if len(diff)!=1:
        return
    x,y=diff[0]
    if not x.isalpha() or not y.isalpha() or min(len(x),len(y))<3:
        return
    def capitalized(word,text):
        return any(t.istitle() and lower(t)==word for t in text.split())
    if not (capitalized(x,source) and capitalized(y,previous)):
        return
    if re.search(r'\b'+x+r'\b',a) and re.sub(r'\b'+x+r'\b',y,a)==reply:
        return 'Sayılar ve çözüm aynı, bir sözcük soru ve yanıtta birlikte değiştirilmiş.'


def key(text):
    return blake2b(text.encode(),digest_size=16).digest()


def shingles(s):
    return {s[i:i+3] for i in range(len(s)-2)},set(TOKEN.findall(s))


def score(x,y,features=shingles):
    if x==y:
        return 1.
    if not x or not y:
        return 0.
    def dice(s,t):
        return 2*len(s&t)/(len(s)+len(t)) if s or t else 0.
    left,words=features(x)
    right,others=features(y)
    return .7*dice(left,right)+.3*dice(words,others)


def features(q):
    # Ufak metin farklarında ortak kalan kelime çiftleri ve karakter parçaları.
    tokens=TOKEN.findall(q)
    pairs={crc32((a+'\0'+b).encode()) for a,b in zip(tokens,tokens[1:])}
    chars={crc32(q[i:i+5].encode()) for i in range(len(q)-4)}
    return nsmallest(6,pairs)+nsmallest(5,chars)


def result(kind,other,pct,reason,tip):
    info=dict(tur=kind,eslesen=other,oneri=tip,guven='yüksek' if kind in ('yakin','cift') else 'orta')
    if pct is not None:
        info['benzerlik']=round(100*pct,1)
    state='incele' if kind in ('yakin','cevap') else 'gecti'
    return state,f'#{other} · {reason}',info


def background(d):
    # Farklı sistem iletileri, geçmiş ve araç tanımları farklı görevler olabilir.
    meta={k:d[k] for k in ('tools','functions') if k in d}
    if isinstance(d.get('messages'),list) and len(d['messages'])>2:
        meta['history']=d['messages'][:-2]
    return key(json.dumps(meta,ensure_ascii=False,sort_keys=True)) if meta else b''


def build(rows,pair,progress,total):
    """Tüm dosya üzerinden aday bulur. Dar kapsamda da önceki satırları görür."""
    exact={};contexts={};candidates=defaultdict(list);samples={}
    matched={}
    cache=lru_cache(maxsize=512)(shingles)
    for i,(r,body,err) in enumerate(rows,1):
        if i%128==0:
            progress(i,total,'Benzer sorular karşılaştırılıyor')
        if err and err.startswith('JSON ·'):
            continue
        d=wrap(json.loads(body))
        q,a=pair(d)
        if not isinstance(q,str) or not isinstance(a,str) or not q.strip() or not a.strip():
            continue
        ctx,question,_,_=context(d,q)
        text=normalize(question)
        if not text:
            continue
        ans=normalize(a)
        ident=key(text)
        bg=background(d)
        evidence=key(normalize(ctx)) if ctx else b''
        namespace=(bg,evidence)
        if ctx:
            # İki tarafı da kaydet. Yanıtsız soru örneklerini tekrar olarak cezalandırma.
            record,ref=contexts.setdefault((bg,ident),(r,evidence))
            if ref!=evidence:
                for one,other in ((r,record),(record,r)):
                    matched.setdefault(one,result('cift',other,None,'Soru aynı, kaynak bağlamı farklı.',
                       'İki örneği koruyun ve eğitim/test ayrımında aynı grupta tutun.'))
        answer_key=key(ans)
        compact=key(SPACE.sub('',ans))
        old=exact.setdefault((namespace,ident),(r,answer_key,compact))
        if old[0]!=r:
            if old[1]!=answer_key and old[2]==compact:
                matched[r]=result('yakin',old[0],None,'Yanıtlar boşluklar çıkarıldığında aynı.',
                                  'Satır sonlarını ve sözcük ayrımlarını karşılaştırın. Kodda girintiler anlamı değiştirebilir.')
            elif old[1]!=answer_key:
                matched[r]=result('cevap',old[0],None,'Aynı soru ve bağlam için farklı yanıt var.',
                                  'İki yanıtın anlamını ve olası çelişkiyi kontrol edin.')
            else:
                matched[r]=result('yakin',old[0],1.,'Normalize edilen soru ve yanıt aynı.',
                                  'Tam tekrar sonucuna ve yazım farklarına bakın.')
            continue
        if ctx or len(text)<12 or len(text)>2500 or len(ans)>4000:
            continue
        keys=[(bg,v) for v in features(text)]
        hits=Counter()
        for k in keys:
            bucket=candidates[k]
            if len(bucket)<48:
                hits.update(bucket)
                bucket.append(r)
        best=None
        samples[r]=(text,ans,question,key(a))
        for ref,count in hits.most_common(8):
            if count<2 and len(text)>24:
                continue
            oldq,olda,_,_=samples[ref]
            if abs(len(text)-len(oldq))>.35*max(len(text),len(oldq)):
                continue
            if abs(len(ans)-len(olda))>.45*max(len(ans),len(olda)):
                continue
            qsim=score(text,oldq,cache)
            if qsim<.8:
                continue
            asim=score(ans,olda,cache)
            sim=.55*qsim+.45*asim
            if sim>=.85 and asim>=.70 and (not best or sim>best[0]):
                best=(sim,ref,oldq)
        if best:
            sim,ref,oldq=best
            reason=different_inputs(text,oldq)
            if sim>=.95 and not reason:
                _,old_answer,old_question,old_key=samples[ref]
                why=variant(text,ans,oldq,old_answer,question,old_question,samples[r][3]==old_key)
                if why:
                    matched[r]=result('varyant',ref,sim,why,'Aynı eğitim grubunda tutun. Çeşitliliği örnekleme sırasında değerlendirin.')
                else:
                    matched[r]=result('yakin',ref,sim,'Soru ve yanıt metinleri çok yakın.',
                                      'Adları ve koşulları karşılaştırın. Otomatik silmeyin.')
            else:
                matched[r]=result('sablon',ref,sim,reason or 'Benzer soru ve yanıt kalıbı.',
                                  'Şablon çeşitliliğini inceleyin. Bu eşleşme tek başına hata sayılmaz.')
    return matched


def check(d,q,a,item):
    if not isinstance(q,str) or not isinstance(a,str) or not q.strip() or not a.strip():
        return None
    if item:
        return item
    if context(d,q)[0] is not None:
        return 'gecti','Aynı soruya ait başka bir bağlam eşleşmesi bulunmadı.'
    if len(q)>2500 or len(a)>4000 or len(q)<12:
        return 'gecti','Soru eşitliği denetlendi. Uzunluk nedeniyle yaklaşık metin karşılaştırması uygulanmadı.'
    return 'gecti','İnceleme eşiğini aşan bir aday bulunmadı.'
