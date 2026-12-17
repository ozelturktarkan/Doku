"""Bağlama dayalı yanıtlarda kaynak metinde izlenemeyen öğeleri seçer."""
import re
from metin import context, finding, lower, mask, verdict
from baglam_kanit import calculation_evidence, name_reason, number_reason

NUMBER=re.compile(r"(?<!\w)(?P<pct>%[ \t]*)?(?P<number>\d+(?:[.,]\d+)*)(?!\d)")
MONTHS='ocak şubat mart nisan mayıs haziran temmuz ağustos eylül ekim kasım aralık'.split()
DATE=re.compile(r'\b(?:(\d{1,2})\s+)?('+'|'.join(MONTHS)+r')\s+(\d{4})\b',re.I)
UNITS={
    'tl':'TL','₺':'TL','lira':'TL','dolar':'USD','usd':'USD','$':'USD','avro':'EUR','euro':'EUR','€':'EUR',
    'km':'km','kilometre':'km','metre':'m','m':'m','kg':'kg','kilogram':'kg','gram':'g','gr':'g',
    'litre':'l','saat':'saat','dakika':'dakika','yıl':'yıl','gün':'gün','ay':'ay',
    'milyon':'milyon','milyar':'milyar','bin':'bin','trilyon':'trilyon'}
UNIT=re.compile(r'^\s*('+'|'.join(re.escape(x) for x in UNITS)+r')(?!\w)',re.I)
NAME=re.compile(r"\b[A-ZÇĞİÖŞÜ][a-zçğıöşüâîû]{2,}(?:[ \t]+[A-ZÇĞİÖŞÜ][a-zçğıöşüâîû]{2,}){1,4}\b")
COMMON=set(('Bu Bir Yani Diğer Ancak Evet Hayır Örneğin Böylece Ayrıca Daha Özellikle Yeni Sadece '
            'İlk Son İkinci Üçüncü Verilen Metinde Yazıda Yanıt Soru Cevap Türkçe Metin Bunun Buna '
            'Bunlar En Kendisi Aynı Daha Başka Tüm Eski Genel Olarak Toplam Bazı Çünkü Kuzey Güney Doğu Batı').split())
REFUSAL=re.compile(r"(?i)\b(?:belirtilm|belirtmi|verilme|verilmiy|vermiyor|bulunm|açıklanm|açıklamı|"
                   r"bahsedilm|değinilm|söylenm|çıkarılam|anlaşılam|içermiy|bilinmi|ulaşılam|"
                   r"yer alma|yer almı|bilgi yok|bilgiye sahip değil|yanıtlanama|anlatılm|"
                   r"sunulm|geçmiyor|yeterli bilgi|paylaşılm|elde edilem|aktarmı|söz edilm|belirsiz|"
                   r"belirlenem|anlatmıyor|tarif etmiyor|bağ kurmuyor|söylemiyor)\w*")
SMALL=dict(enumerate('sıfır bir iki üç dört beş altı yedi sekiz dokuz on'.split()))


def normal(value):
    if re.fullmatch(r'[1-9]\d{0,2}(?:[.,]\d{3})+',value):
        return value.replace('.','').replace(',','')
    value=value.replace(',','.')
    if value.isdigit() and len(value)<=4:
        return str(int(value))
    return value


def numbers(t):
    for m in NUMBER.finditer(t):
        start,end=m.span()
        if (start==0 or t[start-1]=='\n') and re.match(r'[.)]\s',t[end:end+2]) and not re.match(r'\.\s*(?:yüzyıl|sıra|büyük|sezon)',t[end:end+20],re.I):
            continue
        unit=UNIT.match(t[end:end+20])
        label=UNITS.get(lower(unit[1])) if unit else None
        if m['pct'] or re.search(r'\byüzde\s*$',t[max(0,start-12):start],re.I):
            label='%'
        yield normal(m['number']),label,start,end+(unit.end() if unit else 0)


def has_name(name,words):
    # Ek almış adları ve soru cümlesindeki ipuçlarını hesaba kat.
    for word in name.split():
        if word in COMMON:
            continue
        stem=lower(word)
        if stem in words:
            continue
        if not any(w.startswith(stem) or (len(w)>=4 and stem.startswith(w)) or
                   (len(stem)>=6 and w[:5]==stem[:5]) for w in words):
            return False
    return True


def check(d,q,a):
    ctx,question,_,_=context(d,q)
    if ctx is None or not isinstance(a,str) or not a.strip():
        return None
    answer=mask(a)
    evidence=lower(mask(ctx))
    question=lower(question)
    notes=[]
    exceptions=[]
    def accept(i,j,why):
        if len(exceptions)<12:
            exceptions.append(dict(konum=i+1,yazilan=a[i:j],neden=why))
    msgs=d.get('messages')
    index=next((i for i in range(len(msgs),0,-1) if isinstance(msgs[i-1],dict)
                and msgs[i-1].get('role')=='assistant'),None) if isinstance(msgs,list) else None

    def add(i,j,kind,why,conf='orta'):
        if len(notes)<8:
            notes.append(finding('yanıt',index,a,0,i,j,kind,why,
                'Bağlamdaki karşılığını kontrol edin. Gerekirse çıkarımı açıklayın veya yanıtı daraltın.',conf))

    absent=bool(REFUSAL.search(answer))
    if not evidence.strip():
        add(0,min(len(a),56),'Boş bağlam','Bağlam alanı boş.')
    if d.get('subcategory')=='rag_qa_unanswerable' and not absent:
        add(0,min(len(a),72),'Yanıtsız soru','Yanıtı bulunmayan soru etiketinde açık bir eksik bilgi ifadesi yok.')

    source_numbers={}
    proof=calculation_evidence(answer,mask(question),evidence)
    for value,unit,_,_ in numbers(evidence):
        source_numbers.setdefault(value,set()).add(unit)
    words=set(re.findall(r'\w+',evidence))
    years={int(v) for v in source_numbers if re.fullmatch(r'(?:1\d{3}|20\d\d)',v)}
    missing=set()
    examined=0
    for value,unit,i,j in numbers(answer):
        examined+=1
        if (value,unit) in missing:
            continue
        if value not in source_numbers:
            why=proof.get((i,j)) or number_reason(value,unit,i,j,answer,evidence,MONTHS)
            if why:
                accept(i,j,why)
                continue
            if value.isdigit() and len(value)<=2 and SMALL.get(int(value)) in words:
                continue
            if unit=='yıl' and value.isdigit() and len(value)<=3 and any(y+int(value) in years for y in years):
                continue
            if absent and value in question:
                continue
            if re.fullmatch(r'(?:1\d{3}|20\d\d)',answer[i:j]) and not unit:
                add(i,j,'Yıl','Yanıttaki yıl bağlamda açıkça yazmıyor.','yüksek')
            else:
                add(i,j,'Tutar veya ölçü' if unit else 'Sayı','Sayısal karşılık bağlamda bulunamadı.')
            missing.add((value,unit))
        elif unit and unit not in source_numbers[value] and None not in source_numbers[value]:
            add(i,j,'Birim','Aynı sayı bağlamda başka bir birimle geçiyor.')
            missing.add((value,unit))
    for m in DATE.finditer(answer):
        month=lower(m[2])
        if any(k[0]==normal(v) for k in missing for v in (m[1],m[3]) if v):
            continue
        if month not in MONTHS:
            continue
        month_id=MONTHS.index(month)+1
        numeric=rf'(?<!\d)0?{month_id}[./-]{m[3]}\b|\b{m[3]}[./-]0?{month_id}\b'
        if month not in words and not re.search(numeric,evidence):
            add(*m.span(),'Tarih','Tarihteki ay bağlamda bulunamadı.')
    source=words|set(re.findall(r'\w+',question))
    for m in NAME.finditer(answer):
        if len(notes)>=8:
            break
        if len([t for t in m[0].split() if t not in COMMON])<2:
            continue
        examined+=1
        if not has_name(m[0],source):
            before=answer[:m.start()].rstrip()
            initial=not before or before.endswith(('.','!','?'))
            abbr=''.join(w[0]for w in m[0].split())
            if before.endswith(abbr+' ('):
                initial='acronym'
            why=name_reason(m[0],evidence+'\n'+question,initial,answer[m.end():m.end()+114])
            if why:
                accept(*m.span(),why)
            else:
                add(*m.span(),'Özel ad','Adın en az bir parçası bağlam veya soruda bulunamadı.')
    return verdict(notes,'İncelenen sayı, tarih ve adlarda belirgin kaynak uyuşmazlığı yok.',
                   incelenen=examined,eksik_bilgi_ifadesi=absent,
                   **({'istisnalar':exceptions} if exceptions else {}))
