"""Kayıtlar arası pasaj, yanıt ve karşıt iddia taraması. Sadece yerel metin."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
import json
import re

import benzer
import celiski
import metin
from veri import wrap

TOOLS = {
    'paragraf': ('Paragraf tekrarı', 'Bağlam, soru veya düz metinde en az 25 ardışık ortak kelime'),
    'yanit_benzer': ('Yanıt benzerliği', 'Sorudan bağımsız aynı yanıtlar, yakın metinler ve ortak yanıt parçaları'),
    'celiski': ('Olası yanıt çelişkisi', 'Aynı soruda veya yakın açıklamalarda karşıt ifadeler ve farklı sayılar'),
}
WORD = re.compile(r'\w+')
LIMIT = 50
BUCKET = 256
PASSAGE = 25
ANSWER = 20
MIN_ANSWER = 8
MIN_SHORT = 3
LABELS = {
    'paragraf': 'Ortak paragraf bulunmadı.',
    'yanit_benzer': 'Yanıt benzerliği eşiğini aşan bir eşleşme bulunmadı.',
    'celiski': 'Tanınan bir karşıt iddia bulunmadı.',
}


def excerpt(text):
    return text if len(text)<=230 else text[:229]+'…'


def tokens(s):
    return tuple(WORD.findall(metin.lower(s)))


def comparable(words):
    return len(words)>=MIN_ANSWER or (len(words)>=MIN_SHORT and sum(map(len,words))>=20)


def contained(a,b):
    # Tek başına kısa ama ayırt edici olan bütün bir yanıt, açıklamalı
    # yanıtta da geçebilir. Genel iki sözcüklü etiketleri eşleştirme.
    small,big=sorted((a,b),key=len)
    return (len(small)<MIN_ANSWER and len(small)<len(big)<=4*len(small)
            and any(big[i:i+len(small)]==small for i in range(len(big)-len(small)+1)))


def prose(s):
    return (isinstance(s,str) and s.strip() and not metin.OTHER.match(s.lstrip())
            and not s.lstrip().startswith(('<','~~~')) and '```' not in s)


class Passages:
    """Önceki metinlerde seyrek, yeni metinde tüm pencereleri tara.

    25 kelimelik her dizinin içinde başlangıcı 13'ün katı olan en az bir
    tam 13'lük pencere vardır. Eşleşme çevresinde iki yönde genişleyerek
    kaymış satır sonlarından bağımsız en uzun ortak diziyi elde et.
    """
    def __init__(self, size):
        self.size=size
        self.width=(size+1)//2
        self.step=size-self.width+1
        self.index=defaultdict(list)
        self.docs={}
        self.limited=False

    def add(self, r, words):
        width,step=self.width,self.step
        if len(words)<self.size:
            return {}
        best={}
        seen={}
        for off in range(len(words)-width+1):
            window=words[off:off+width]
            for other,start in self.index.get(hash(window),()):
                diagonal=(other,start-off)
                if off < seen.get(diagonal,0):
                    continue
                previous=self.docs[other]
                if previous[start:start+width]!=window:
                    continue
                lo,hi=0,width
                while off+lo>0 and start+lo>0 and words[off+lo-1]==previous[start+lo-1]:
                    lo-=1
                while (off+hi<len(words) and start+hi<len(previous)
                       and words[off+hi]==previous[start+hi]):
                    hi+=1
                seen[diagonal]=off+hi-width+1
                n=hi-lo
                if n>=self.size and (other not in best or n>best[other][0]):
                    best[other]=(n,off+lo,start+lo)
        self.docs[r]=words
        for off in range(0,len(words)-width+1,step):
            bucket=self.index[hash(words[off:off+width])]
            if len(bucket)<BUCKET:
                bucket.append((r,off))
            else:
                self.limited=True
        return best


class Matches:
    """Her eşleşmeyi iki yönde raporla. Filtreli sonuçlar da tüm dosyayı görür."""
    def __init__(self, enabled):
        self.items={k:{} for k in TOOLS if k in enabled}
        self.limited=set()

    def include(self,key,r):
        self.items[key][r]={'adet':0,'eslesmeler':[],'incele':False,'turler':[], 'uyarilar':[]}

    def record(self,key,r,other,kind,review,**detail):
        item=self.items[key][r]
        item['adet']+=1
        item['incele'] |= review
        if kind not in item['turler']:
            item['turler'].append(kind)
        if review and kind not in item['uyarilar']:
            item['uyarilar'].append(kind)
        hits=item['eslesmeler']
        hits.append(dict(eslesen=other,tur=kind,incele=review,**detail))
        if len(hits)>LIMIT:
            hits.sort(key=rank)
            hits.pop()

    def result(self,key,r):
        entry=self.items[key].get(r)
        if entry is None:
            return None
        if not entry['adet']:
            return 'gecti',LABELS[key]
        hits=sorted(entry['eslesmeler'],key=rank)
        info=dict(adet=entry['adet'],eslesmeler=hits,turler=entry['turler'],uyarilar=entry['uyarilar'],eslesen=hits[0]['eslesen'])
        return ('incele' if entry['incele'] else 'gecti',
                f"{entry['adet']} eşleşme · #{info['eslesen']} · {hits[0]['tur']}",info)


def rank(x):
    return (not x['incele'],-x.get('benzerlik',0),-x.get('kelime',0),x['eslesen'])


def paragraph(found, index, r, text):
    if not prose(text):
        return
    words=tokens(text)
    if len(words)<PASSAGE:
        return
    found.include('paragraf',r)
    for other,(n,i,j) in index.add(r,words).items():
        phrase=excerpt(' '.join(words[i:i+min(n,45)])+('…' if n>45 else ''))
        for row,ref,offset,peer in ((r,other,i,j),(other,r,j,i)):
            found.record('paragraf',row,ref,'Ortak kaynak metni',False,
                         kelime=n,baslangic=offset+1,diger_baslangic=peer+1,kesit=phrase)


@dataclass
class Reply:
    text: str
    original: str
    words: tuple
    scope: tuple | None
    term_count: int
    numbers: list


class Answers:
    def __init__(self, found):
        self.found=found
        self.compare='yanit_benzer' in found.items
        self.check='celiski' in found.items
        self.passages=Passages(ANSWER)
        self.index=defaultdict(list)
        self.questions=defaultdict(list)
        self.exact=defaultdict(list)
        self.docs={}
        self.cache=lru_cache(maxsize=256)(benzer.shingles)

    def add(self,r,d,question,context,answer):
        if not prose(answer):
            return
        words=tokens(answer)
        if not words:
            return
        eligible_answer=comparable(words)
        if self.compare and eligible_answer:
            self.found.include('yanit_benzer',r)
        qkey=celiski.question(question)
        eligible=self.check and qkey and d.get('subcategory')!='rag_qa_unanswerable'
        if eligible:
            self.found.include('celiski',r)
        if not eligible and not (eligible_answer and self.compare):
            return
        # Yanıt adayları soru benzerliğine bağlı değildir. Soru eşitliği
        # kısa ve farklı yazılmış çelişkili yanıtlar için ek aday sağlar.
        text=benzer.normalize(answer)
        terms={w for w in words if len(w)>=3}
        signature=None
        candidates=set()
        similar=set()
        shorter=set()
        if eligible:
            signature=(benzer.background(d),benzer.key(benzer.normalize(context or '')),qkey)
            same=self.questions[signature]
            candidates.update(same)
            if len(same)<BUCKET:
                same.append(r)
            else:
                self.found.limited.add('celiski')
        spans=self.passages.add(r,words) if self.compare and eligible_answer else {}
        candidates.update(spans)
        if eligible_answer:
            # Yakın yanıtlar için kelime kümelerinde en az %40 Dice.
            # Tam diziler ve kesintisiz ortak parçalar bu süzgece bağlı değil.
            hits=Counter()
            for word in terms:
                hits.update(self.index[word])
            similar={k for k,count in hits.items()
                     if count*5>=len(terms)+self.docs[k].term_count}
            candidates.update(similar)
            if self.compare:
                # Kısa yanıtın tüm içerik kelimeleri daha uzunda bulunabilir.
                if len(words)<4*MIN_ANSWER:
                    shorter={k for k,count in hits.items()
                             if min(len(words),len(self.docs[k].words))<MIN_ANSWER
                             and count>=3 and count==min(len(terms),self.docs[k].term_count)
                             and max(len(words),len(self.docs[k].words))<4*MIN_ANSWER}
                    candidates.update(shorter)
                bucket=self.exact[benzer.key(' '.join(words))]
                candidates.update(bucket)
                if len(bucket)<BUCKET:
                    bucket.append(r)
                else:
                    self.found.limited.add('yanit_benzer')
            for word in terms:
                bucket=self.index[word]
                if len(bucket)<4096:
                    bucket.append(r)
                else:
                    self.found.limited.update(k for k in ('yanit_benzer','celiski')
                                              if k in self.found.items)
        # Numaralı madde başlıkları değişse bile aynı tarif tanınabilir.
        numeric=celiski.NUMBER.findall(re.sub(r'(?m)^\s*\d+[.)]\s+', '', answer))
        for other in sorted(candidates):
            old=self.docs[other]
            same=signature is not None and signature==old.scope
            span,i,_=spans.get(other,(0,0,0))
            both=eligible_answer and comparable(old.words)
            equal=both and words==old.words
            sim=benzer.score(text,old.text,self.cache) if both else 0.
            partial=other in shorter and sim>=.40 and contained(words,old.words)
            if self.compare and both and (span or equal or partial or (other in similar and sim>=.80)):
                if partial:
                    kind,warning='Kısa yanıt diğerinde geçiyor',False
                elif numeric!=old.numbers:
                    # Farklı yıldız, miktar veya tarih listeleri çoğu kez
                    # şablondur. Bir sayı eksilmişse ayrıca incelemeye al.
                    left,right=Counter(numeric),Counter(old.numbers)
                    kind,warning='Farklı sayılarla benzer yanıt',sim>=.80 and (left<right or right<left)
                elif equal:
                    kind,warning='Aynı yanıt',len(words)>=MIN_ANSWER
                elif sim>=.90 or (sim>=.80 and span):
                    kind,warning='Yakın yanıt',True
                elif span:
                    kind,warning='Ortak yanıt parçası',False
                else:
                    kind,warning='Benzer yanıt kalıbı',False
                for row,ref,msg,peer in ((r,other,answer,old.original),(other,r,old.original,answer)):
                    detail=dict(benzerlik=round(100*sim,1),kesit=excerpt(msg),diger=excerpt(peer))
                    if span:
                        detail.update(kelime=span,ortak=excerpt(' '.join(words[i:i+min(span,45)])))
                    self.found.record('yanit_benzer',row,ref,kind,warning,**detail)
            if (eligible and old.scope and words!=old.words and (same or
                    (other in similar and sim>=.70 and signature[:2]==old.scope[:2]))):
                conflict=celiski.conflict(answer,old.original,same)
                if conflict:
                    kind,x,y=conflict
                    for row,ref,s,t in ((r,other,x,y),(other,r,y,x)):
                        self.found.record('celiski',row,ref,kind,True,kesit=excerpt(s),diger=excerpt(t))
        self.docs[r]=Reply(text,answer,words,signature,len(terms),numeric)


def build(rows,pair,enabled,progress,total):
    found=Matches(enabled)
    sources=Passages(PASSAGE) if 'paragraf' in enabled else None
    answers=Answers(found) if 'yanit_benzer' in enabled or 'celiski' in enabled else None
    for i,(r,body,err) in enumerate(rows,1):
        if i%128==0:
            progress(i,total,'Ortak metinler ve yanıtlar karşılaştırılıyor')
        if err and err.startswith('JSON ·'):
            continue
        d=wrap(json.loads(body))
        q,a=pair(d)
        ctx,question,_,_=metin.context(d,q)
        # Üretilmiş kod, hesap ve şema şablonlarını eski araçlar inceler.
        template=(d.get('origin')=='programmatic' and d.get('category') in
                  ('math_reasoning','logic_reasoning','structured_output'))
        if not ctx and (template or d.get('tools') or d.get('functions') or
                        d.get('category')=='tool_calling'):
            continue
        if sources:
            source=ctx or question or next((d[k] for k in ('metin','text','content','$')
                                             if isinstance(d.get(k),str)),None)
            paragraph(found,sources,r,source)
        if answers:
            answers.add(r,d,question,ctx,a)
    if sources and sources.limited:
        found.limited.add('paragraf')
    if answers and answers.passages.limited:
        found.limited.add('yanit_benzer')
    return found
