"""Kişi adının değiştiği sayısal soruları yaklaşık benzerlik eşiği kullanmadan grupla."""
from collections import defaultdict
import json
import re
import unicodedata

from metin import context
from odeme import NAME
from veri import wrap


# Yalnızca öznesi ile işlem ilişkisi belirgin sayısal anlatımlar.
START = re.compile(rf"^({NAME})(?:,? (?:tanesi |önce \d|[0-9]+ (?:gün|saat|dakika|elma|kitap|kalem|defter|bilet|TL)\b)"
                   r"|['’](?:n?[ıiuü]n) \d+(?:[.,]\d+)? TL birikimi var\b)")
HEADING = {'Bir','İki','Toplam','Soru','Süre','Fiyat','Önce','Sonra','Günde','Her','İlk','Son'}
GAPS = re.compile(r'\s+')


def standalone(d):
    """Tek başına karşılaştırılamayan ek bağlam ve araç iletilerini ele."""
    if d.get('tools') or d.get('functions') or d.get('tool_calls') or d.get('function_call'):
        return False
    if any(d.get(k) for k in ('system','history','input','bağlam','baglam','context')):
        return False
    if 'messages' in d:
        msgs=d['messages']
        if not isinstance(msgs,list) or len(msgs)!=2 or any(
                not isinstance(v,dict) or v.get('role')!=role or set(v)-{'role','content'}
                for v,role in zip(msgs,('user','assistant'))):
            return False
    return True


def signature(d, pair):
    q, a = pair(d)
    if not isinstance(q,str) or not isinstance(a,str) or len(q)>4096 or len(a)>8192 or not a.strip():
        return None
    if not standalone(d):
        return None
    q=unicodedata.normalize('NFC',q.strip())
    m=START.match(q)
    if not m or m[1] in HEADING or context(d,q)[0] is not None:
        return None
    if '`' in q or '`' in a or a.lstrip().startswith(('{','[','<')):
        return None
    # Parçaları ayrı tutarak sayıyı, adı geçtiği her konumu ve sözcük sınırlarını koru.
    person=m[1]
    token=re.compile(r'\b'+re.escape(person)+r"\b(['’]n?[ıiuü]n\b)?")
    def parts(s):
        chunks=token.split(GAPS.sub(' ',unicodedata.normalize('NFC',s).strip()))
        # Tamlayan eki adla uyumlu değişebilir, ekin varlığı ise korunur.
        return tuple(bool(v) if i%2 else v for i,v in enumerate(chunks))
    return (parts(q),parts(a)),person


def build(rows,pair,progress,total):
    buckets=defaultdict(list)
    for i,(r,body,err) in enumerate(rows,1):
        if i%512==0:
            progress(i,total,'Kişi adı değişen sorular gruplanıyor')
        if err and err.startswith('JSON ·'):
            continue
        item=signature(wrap(json.loads(body)),pair)
        if item:
            key,name=item
            buckets[key].append((r,name))
    matches={}
    for entries in buckets.values():
        first,name=entries[0]
        unique={}
        for r,s in entries:
            unique.setdefault(s,r)
        if len(unique)==1:
            for r,_ in entries:
                matches[r]=('gecti','Farklı bir kişi adıyla aynı soru ve yanıt bulunmadı.')
            continue
        other=next(n for s,n in unique.items() if s!=name)
        for r,s in entries:
            if unique[s]!=r:
                matches[r]=('gecti',f'Aynı kişi adıyla #{unique[s]} kaydı var. Tam tekrar denetimine bakın.')
                continue
            ref=other if s==name else first
            info=dict(grup=first,adet=len(unique),eslesen=ref,ilk=r==first,
                      oneri='Yanıtı ve değişen kişi adını karşılaştırın. Eğitimdeki ağırlığına göre örnek seçin.')
            reason=f'#{first} ile başlayan {len(unique)} kayıtlık grupta kişi adı dışında soru ve yanıt aynı.'
            if r==first:
                reason+=' Bu satır karşılaştırma için ilk örnek.'
            matches[r]=('gecti' if r==first else 'incele',reason,info)
    return matches
