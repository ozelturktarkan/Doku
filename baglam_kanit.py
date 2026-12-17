"""Kaynakta farklı biçimde yer alan ad ve sayıların sınırlı, izlenebilir eşlemeleri."""
import re
from datetime import date
from decimal import Decimal
from metin import lower

def fold(text):
    return lower(text).translate(str.maketrans("âîû","aiu"))


# Eşlemeler ancak ilgili karşılık kaynakta bulunuyorsa kullanılır.
TERMS=[
    (r'\b(?:abd|amerika|amerikan|united states)\b','amerika birleşik devletleri'),
    (r'\bnational library of medicine\b','ulusal tıp kütüphanesi'),
    (r'\bnational [iı]nstitutes of health\b','ulusal sağlık enstitüleri'),
    (r'\battribution.noncommercial\b','atıf gayriticari'),
    (r'\btarihi ingiltere\b','historic england'),
    (r'\bnasyonal sosyalist parti','nazi parti'),
    (r'\bnazi(?:ler)?\b','nazi almanyası'),
    (r'\balman reich\b','alman imparatorluğu'),
    (r'\bvenedik\b','venedik cumhuriyeti'),
    (r'\bluftwaffe\b','alman luftwaffe'),
    (r'\bsd\b(?=.*\b(?:emn+i?yet|rsha|sicherheitsdienst)\b)|\b(?:emn+i?yet|rsha|sicherheitsdienst)\b.*\bsd\b','güvenlik servisi'),
    (r'\bortaçağ','orta çağ'),
]
TERMS=[(re.compile(k),v)for k,v in TERMS]
INTRO={'adları','olayları','metnin','önce'}
def close_spelling(a,b):
    # Tek harf farkına ancak aynı çok sözcüklü adın diğer parçası eşleşirse bakılır.
    if min(len(a),len(b))<6 or len(a)!=len(b) or a[:2]!=b[:2]:
        return False
    diff=[i for i,(x,y)in enumerate(zip(a,b))if x!=y]
    return len(diff)==1 or (len(diff)==2 and diff[1]==diff[0]+1 and a[diff[0]:diff[1]+1]==b[diff[0]:diff[1]+1][::-1])


def name_reason(name,source,initial,following=''):
    text=fold(source)
    parts=fold(name).split()
    # "Biri ... , diğeri ..." kalıbında da kalan adın tamamını kaynakta ara.
    if (initial is True and parts[0]=='biri' and len(parts)>1
            and re.match(r"^[^.!?;\n,]{0,100},[ \t]+diğeri\b",following,re.I)
            and re.search(r'\b'+re.escape(' '.join(parts[1:]))+r'\b',text)):
        return 'Cümle başındaki “Biri” zamir. Ardındaki ad kaynakta aynen geçiyor.'
    if initial is True and parts[0] in INTRO:
        parts=parts[1:]
    if not parts:return None
    words=set(re.findall(r'\w+',text))
    if len(parts)==1 and parts[0] in words:
        return 'Cümlenin başındaki sözcük özel ada ait değil.'
    # Örneğin IC (Index Catalogue). Açılımın hemen önünde aynı kısa ad olmalı.
    acronym=''.join(t[0]for t in parts).replace('ı','i')
    if len(parts)>1 and re.search(r'\b'+re.escape(acronym)+r'\b',text.replace('ı','i')) and initial=='acronym':
        return 'Açılımın baş harfleri kaynakta kullanılan kısaltmayla eşleşiyor.'
    def present(t):
        return t in words or any(w.startswith(t) or (len(w)>=5 and t.startswith(w) and
            t[len(w):] in ('nin','nın','nun','nün','sinin','sının','yla','yle','sıyla','siyle'))
            for w in words if len(t)>=4)
    base=[p for p in parts if not present(p)]
    if not base:return 'Yazım, düzeltme işareti veya çekim farkı.'
    for pattern,expansion in TERMS:
        if pattern.search(text):
            words.update(expansion.split())
    missing=[p for p in parts if not present(p)]
    if not missing:return 'Kaynakta aynı adın kısa, çevrilmiş veya birleşik biçimi var.'
    if len(missing)==1 and len(parts)>1:
        # Kaynakta adın parçaları yan yana da bulunmalı.
        idx=parts.index(missing[0])
        tokens=re.findall(r'\w+',text)
        for j,token in enumerate(tokens):
            if not close_spelling(missing[0],token):continue
            if j>=idx and all(k==idx or (0<=j-idx+k<len(tokens) and tokens[j-idx+k]==p) for k,p in enumerate(parts)):
                return 'Aynı çok sözcüklü ad içinde tek harf veya harf sırası farkı.'
    return None


# Sayıları genel binlik ayracı kurallarına sokmadan, doğrudan işlemdeki
# yazım üzerinden karşılaştır. İstisna yalnızca doğrulanan konumlara aittir.
FACTOR=r'[0-9]{1,8}(?:[.,][0-9]{1,2})?'
PRODUCT=re.compile(
    rf'^\s*({FACTOR})[ \t]*[×*][ \t]*({FACTOR})[ \t]*=[ \t]*'
    r'([0-9]{1,16}(?:[.,][0-9]{1,4})?)(?=[ \t]*(?:\.(?:\s|$)|$))')
RATE=re.compile(r'(?<![\d+\-−])%[ \t]*([0-9]{1,3})(?!\w|[.,][0-9])')
AMOUNT=r'([0-9]{1,9})[ \t]+birim(?:e|den|dir|lik)?\b'
EXAMPLE=re.compile(
    rf'\b(?:örneğin|örnek olarak),?[ \t]+{AMOUNT}(?:[ \t]+(?:varsa|için|üzerinden))?,?'
    rf'[ \t]+(?:bu[ \t]+)?(?:pay|tutar)[ \t]+{AMOUNT}'
    rf'(?:\.[ \t]+(?:(?:para|tutar|miktar)[ \t]+)?{AMOUNT}'
    rf'(?:[ \t]+(?:düşerse|çıkarsa|olursa))?,?[ \t]+aynı (?:oran|pay)[ \t]+{AMOUNT})?',
    re.I)


def calculation_evidence(answer,question,source):
    """Yalnızca açık çarpım ve kaynakta oranı verilen örneklerin kanıtı."""
    proof={}
    m=PRODUCT.match(answer)
    if m:
        x,y,z=(Decimal(v.replace(',','.')) for v in m.groups())
        def given(raw,text):
            number=re.escape(raw.replace(',','.')).replace(r'\.',r'[.,]')
            return re.search(r'(?<![\w.,%+\-−])'+number+r'(?!\w|[.,]\d)',text)
        if (x*y==z and given(m[1],question) and given(m[2],question)
                and given(m[1],source)):
            why=f'Sorudaki çarpanlarla işlem doğrulandı. {m[1]} × {m[2]} = {m[3]}'
            proof.update((m.span(k),why) for k in (1,2,3))
    if '%' not in answer or 'birim' not in answer:
        return proof
    rates={int(r[1]) for r in RATE.finditer(answer)}
    if len(rates)!=1:
        return proof
    rate=rates.pop()
    if not 0<rate<=100 or not any(int(r[1])==rate for r in RATE.finditer(source)):
        return proof
    for m in EXAMPLE.finditer(answer):
        if not RATE.search(answer,max(0,m.start()-120),m.start()):
            continue
        pairs=(1,3) if m[3] else (1,)
        if all(int(m[k])>0 and int(m[k])*rate==100*int(m[k+1]) for k in pairs):
            for k in pairs:
                why=f'Örnekte {m[k]} birimin kaynakta belirtilen %{rate} payı {m[k+1]} birim.'
                proof[m.span(k)]=proof[m.span(k+1)]=why
    return proof


ONES='sıfır bir iki üç dört beş altı yedi sekiz dokuz'.split()
TENS=['']+'on yirmi otuz kırk elli altmış yetmiş seksen doksan'.split()
ORD='sıfırıncı birinci ikinci üçüncü dördüncü beşinci altıncı yedinci sekizinci dokuzuncu'.split()
TORD=['']+'onuncu yirminci otuzuncu kırkıncı ellinci altmışıncı yetmişinci sekseninci doksanıncı'.split()


def written(val,ordinal):
    tens,ones=divmod(val,10)
    if not ones and tens:return (TORD if ordinal else TENS)[tens]
    word=(ORD if ordinal else ONES)[ones]
    return TENS[tens]+r'[ \t]*'+word if tens else word


def short_years(text):
    for m in re.finditer(r'\b(\d{3,4})[–-](\d{2})\b',text):
        start=int(m[1])
        stop=(start//100)*100+int(m[2])
        if start<stop and re.search(r'\byıl',text[m.end():m.end()+25]):
            yield str(stop)


def day_intervals(text,months):
    dates=r'\b(\d{1,2})\s+('+'|'.join(months)+r')(?:\s+(\d{4}))?'
    for m in re.finditer(dates+r"(?:\s*[-–—]\s*|\s+ile\s+|['’]t[ae] başla\w*,\s*)"+dates+r'\b',text):
        if not m[6]:continue
        try:
            first=date(int(m[3]or m[6]),months.index(m[2])+1,int(m[1]))
            last=date(int(m[6]),months.index(m[5])+1,int(m[4]))
        except ValueError:continue
        yield (last-first).days


def number_reason(value,unit,i,j,answer,src,months):
    if len(value)>18 or not re.fullmatch(r'\d+(?:\.\d+)?',value):return None
    tail=lower(answer[j:j+35])
    if value.isdigit() and len(value)<=2:
        num=int(value)
        ordinal=tail.startswith('.')
        if num>=10 and re.search(r'\b'+written(num,ordinal)+r'\b',src):
            return 'Kaynakta sayı yazıyla verilmiş.'
        if re.match(r'\.\s*yüzyıl',tail) and any((int(t)-1)//100+1==num for t in re.findall(r'\b(\d{3,4})\s+(?:tarihli|yıl\w*)',src)):
            return 'Belgedeki yılın karşılığı olan yüzyıl.'
        if unit=='gün' and num in day_intervals(src,months):
            return 'Başlangıç ve bitiş tarihleri arasındaki gün farkı.'
        if re.match(r'\s+sezon\b',tail) and any(int(b)-int(a)==num for a,b in re.findall(r'\b(\d{4})[-–](\d{4})\s+yılları\b',src)):
            return 'Metindeki başlangıç ve bitiş yıllarıyla uyumlu sezon sayısı.'
        if num==0 and tail.startswith('°') and 'meridyen' in src and re.search(r'(?:başlangıç|birincil|ana) meridyen',src):
            return 'Başlangıç meridyeninin derece karşılığı.'
    if value in short_years(src) and re.search(r'\b\d{3,4}[–-]$',answer[max(0,i-6):i]):
        return 'Kısaltılmış bitiş yılı açık yazılmış.'
    if value.isdigit() and len(value)>=4:
        grouped=f'{int(value):,}'.replace(',',r'[ \u00a0\u202f]')
        if re.search(r'(?<!\d)'+grouped+r'(?!\d)',src):
            return 'Kaynakta binlik grupları boşlukla ayrılmış.'
    if unit=='l' or re.match(r'\s+litr',tail):
        for m in re.finditer(r'\b(\d{1,4})\s+katı\b[^.!?\n]{0,150}[. ]+\s*[^.!?\n]{0,70}?\b(\d{1,4})\s+litre',src):
            if int(m[1]) and Decimal(value)*int(m[1])==int(m[2]):
                return 'Kaynağın verdiği toplam hacim ve kat sayısından hesaplanıyor.'
    if 'ışık yılı' in src and 'kilometre' in lower(answer):
        for x in re.findall(r'\b(\d{1,6}(?:[.,]\d{1,6})?)\s+ışık yılı',src):
            rate=Decimal('9.46')
            base=Decimal(x.replace(',','.'))
            v=Decimal(value)
            if v==rate and re.search(r'9[.,]46\s+trilyon\s+kilometre',answer):
                return 'Bir ışık yılının trilyon kilometre cinsinden yaklaşık değeri.'
            if unit=='trilyon' and v==round(base*rate,1):
                return 'Kaynak uzaklığının trilyon kilometreye dönüşümü doğrulandı.'
    if 'esneklik' in src or 'esnekliği' in src:
        for a,b in re.findall(r'örneğin\s+[−-](\d{1,6}(?:[.,]\d+)?)\s+[^.]{0,50}?\s(\d{1,6}(?:[.,]\d+)?)\s',lower(answer)):
            if a==b and a.replace(',','.')==value:
                return 'Açıkça örnek olarak belirtilen mutlak değer hesabı.'
    return None
