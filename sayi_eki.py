"""Doku v3.2 · Rakamla yazılan sayıların eklerini okunuştan denetle."""
import json
import re
from functools import lru_cache

BIRLER = 'sıfır bir iki üç dört beş altı yedi sekiz dokuz'.split()
ONLAR = '_ on yirmi otuz kırk elli altmış yetmiş seksen doksan'.split()
BASAMAK = ['', 'bin', 'milyon', 'milyar', 'trilyon', 'katrilyon']
UNLU = 'aeıioöuü'
SERT = 'fstkçşhp'
KESME = "'’"
KUCULT = str.maketrans('Iİ','ıi')
ALANLAR = {'yanıt':'ek_yanit', 'soru':'ek_soru', 'bağlam':'ek_baglam'}
UST = '⁰¹²³⁴⁵⁶⁷⁸⁹'
USTE = str.maketrans('0123456789',UST)
DUZE = str.maketrans(UST,'0123456789')
# Nokta sıra sayısında kesmenin yerine kullanılmış olabilir. Diğer noktalı
# ifadeleri (alan adları vb.) yalnızca bilinen sıra ekiyle kabul et.
ADAY = re.compile(
    r"(?<!\w)(?P<sayi>[0-9]{1,18}(?:[⁰¹²³⁴⁵⁶⁷⁸⁹]{1,3}|(?:[.,:/–-][0-9]{1,18}){0,5}))"
    r"(?P<ayrac>\.?[ \t\xa0]{0,3}['’‘ʼ′´`][ \t\xa0]{0,3}|\.)?"
    r"(?P<ek>[a-zçğıöşüA-ZÇĞİÖŞÜ]{1,20})\b")
ATLA = re.compile(
    r'```.*?(?:```|\Z)|~~~.*?(?:~~~|\Z)|(?<!\w)`[^`\n]+`'
    r'|<(tool_call|tool_result|tool_response|tools)\b[^>]*>.*?(?:</\1>|\Z)'
    r'|https?://\S+', re.S|re.I)
BAGLAM = re.compile(r'(?im)^Bağlam\s*:')
SORU = re.compile(r'(?im)^Soru\s*:')
DEGER = re.compile(r'[0-9]')
# A, I ve D, önceki ünlüye ve son ünsüze göre değişir. Y, S, N, Ş yalnızca
# ünlüyle biten bir sayıda gelir. J, ünlüden sonra düşen dar ünlüdür.
KALIPLAR = (
    'YA YI SI NIn YlA DA DAn DAki DIr YDI Yken YmIş '
    'DAyIm DAyIz DAydI DAdIr DAnDIr DAnDI DAymIş '
    'SInI SInA SInIn SIndA SIndAn SIndAki SIylA SIdIr '
    'lI lIk lIktIr lIktA lIğI lIğInI lIğIndA lAr lArI lArIn lArA '
    'lArDA lArDAn lArDAki lArlA lArInI lArInIn lArIndA lArIndAn '
    'JncI JncIsI JncIyI JncIyA JncInIn JncIsInI JncIsInIn JncIsInA '
    'JncIsIndA JncIsIndAn JncIlIk JncIDIr JncIydI '
    'ŞAr ŞArlI'
).split()
SES = {'A':'[ae]', 'I':'[ıiuü]', 'D':'[dt]', 'J':'[ıiuü]?',
       'Y':'y?', 'S':'s?', 'N':'n?', 'Ş':'ş?'}
EKLER = [(k, re.compile(''.join(SES.get(c,c) for c in k))) for k in KALIPLAR]


def oku(digits):
    """En çok altı üçlü basamak grubunu oku. 'Bir bin' ve 'bir yüz' denmez."""
    digits=digits.lstrip('0') or '0'
    if len(digits)>3*len(BASAMAK):
        return
    if digits=='0':
        return 'sıfır'
    words=[]
    for pos in reversed(range((len(digits)+2)//3)):
        stop=len(digits)-pos*3
        n=int(digits[max(0,stop-3):stop])
        if n==0:
            continue
        if not (pos==1 and n==1):
            if n>=200:
                words.append(BIRLER[n//100])
            if n>=100:
                words.append('yüz')
            if n//10%10:
                words.append(ONLAR[n//10%10])
            if n%10:
                words.append(BIRLER[n%10])
        if pos:
            words.append(BASAMAK[pos])
    return ' '.join(words)


def okunan(s):
    # Kesirlerde payda, aralıklarda ve tarihlerde son sayı, ondalıkta kesir kısmı.
    if re.fullmatch(r'[1-9][0-9]{0,2}(?:\.[0-9]{3})+',s):
        return oku(s.replace('.',''))
    if re.fullmatch(r'[0-9]{1,2}[:.][0-9]{2}(?::[0-9]{2})?',s):
        parts=re.split('[:.]',s)
        if int(parts[0])<=23 and all(int(p)<60 for p in parts[1:]):
            # Tam saatte dakika ve saniyelerin sıfırları okunmaz.
            while len(parts)>1 and parts[-1]=='00':
                parts.pop()
            return oku(parts[-1])
    return oku(re.split(r'[^0-9]',s)[-1])


def ekle(word,pattern):
    last=word[-1]
    vowel=next(c for c in reversed(word) if c in UNLU)
    suffix=''
    for letter in pattern:
        if letter in 'YSNŞ':
            if last not in UNLU:
                continue
            c=letter.lower()
        elif letter=='A':
            c='a' if vowel in 'aıou' else 'e'
        elif letter in ('I','J'):
            if letter=='J' and last in UNLU:
                continue
            c='ıiuü'['aıeiouöü'.index(vowel)//2]
        elif letter=='D':
            c='t' if last in SERT else 'd'
        else:
            c=letter
        suffix+=c
        last=c
        if c in UNLU:
            vowel=c
    return suffix


@lru_cache(maxsize=512)
def kokler(tail):
    return [k for k,pattern in EKLER if pattern.fullmatch(tail)]


# Yalnızca adın hemen arkasındaki sayı için ikinci bir okuma dene.
# Türkçe son sesler yaklaşık telaffuzu temsil eder. Her büyük harfli
# sözcüğü ad saymak, "Ankara 2023'de" gibi yanlışları gizler.
ESER = re.compile(r'(?<!\w)(Silent[ \t]+Hill|WrestleMania|Hugo[ \t]+\d+[ \t]+in|Galactica)[ \t]+$',re.I)
ING_SON = {
    1:'van', 2:'tu', 3:'tri', 4:'for', 5:'fayv', 6:'siks', 7:'sevın', 8:'eyt', 9:'nayn',
    10:'ten', 11:'ilevın', 12:'tvelv', 13:'törtin', 14:'fortin', 15:'fiftin',
    16:'sikstin', 17:'sevıntin', 18:'eytin', 19:'nayntin', 20:'tventi', 30:'törti',
    40:'forti', 50:'fifti', 60:'siksti', 70:'sevınti', 80:'eyti', 90:'naynti',
}
PARA = {'$':'dolar', '₺':'lira', '€':'avro', '£':'sterlin'}


def diger_okunus(match):
    s=match['sayi']
    left=match.string[max(0,match.start()-64):match.start()]
    if left[-1:] in PARA and re.fullmatch(r'\d+(?:[.,]\d+)*',s):
        return PARA[left[-1]],'Tutarın sonunda para birimi okunabilir.'
    if not s.isdigit() or s.startswith('0'):
        return
    title=ESER.search(left)
    if not title:
        return
    # Yıl biçimindeki dizi adı için son iki basamak, diğerlerinde bölüm numarası.
    if title[1].lower()=='galactica':
        if len(s)!=4:
            return
    elif len(s)>2:
        return
    part=int(s[-2:])
    word=ING_SON.get(part if part<20 or part%10==0 else part%10)
    if word:
        return word,f'“{title[1]} {s}” adındaki sayı İngilizce okunabilir.'


def us_kaybi(match,tail):
    """Üs işareti kaybolmuşsa ancak açık okunuşla doğrulandığında geri öner."""
    s=match['sayi']
    right=match.string[match.end():match.end()+120]
    if not re.match(r'\s*\(',right) or not s.isdigit():
        return
    for i in range(max(1,len(s)-3),len(s)):
        base,power=oku(s[:i]),oku(s[i:])
        if tail==ekle(power,'DAn') and right.lstrip().startswith(f'({base} üssü {power}{tail})'):
            return dict(yazilan=match[0],oneri=[s[:i]+s[i:].translate(USTE)+tail],
                        son_sozcuk=power,neden='Parantezdeki okunuş bir üs gösteriyor. Üst simgeden sonra kesme kullanılmaz.')


def denetle(match):
    """Kapsam dışına None, olağan yazıma {}, uyarı veya ek okumaya açıklama döndürür."""
    s,sep,raw=match.groups()
    sep=sep or ''
    tail=raw.translate(KUCULT).lower()
    if sep in ('','.') and raw!=tail:
        return
    if not sep and len(tail)==1:
        # 2a, 576i, 1e-6 vb. sembol ve teknik adlar çoğunlukla ek değildir.
        following=match.string[match.end():match.end()+32]
        if not re.match(r'\s+(?:böl|çarp|ekle|çıkar|kadar|ulaş|eşit|yüksel|düş|indi|geldi|geç)',following):
            return
    extra=''
    if sep=='.' and tail in ('sı','si'):
        patterns=['JncIsI']
    elif sep and tail in ('dr','tr'):
        patterns=['DA','DIr']
    elif sep and re.fullmatch('n[ıiuü]',tail):
        patterns=['YI']
    elif sep and tail in ('ninden','nından','nundan','nünden'):
        patterns=['SIndAn']
    elif re.fullmatch('n[dt][ae]n',tail):
        patterns=['SIndAn']
    elif sep and re.fullmatch('[dt][ae](?:hizmete|kurulan|yapılan|başlayan|açılan|doğan|yılında)',tail):
        patterns=['DA']
        extra=' '+raw[2:]
    else:
        patterns=kokler(tail)
    if not patterns or (sep=='.' and not patterns[0].startswith('JncI')):
        return
    if '/' in s and 'SI' in patterns and 'YI' in patterns:
        # "Deponun 1/2'si" iyelik, "1/2'yi topla" belirtme durumudur.
        # İpucu yoksa iki yorumu da öner.
        before=match.string[max(0,match.start()-60):match.start()]
        if re.search(r'\w+[ıiuü]n\s+$',before,re.I):
            patterns=['SI']
    if not sep and tail in ('di','dı','du','dü','ti','tı','tu','tü','ken'):
        return
    if s[-1] in UST:
        power=oku(s.lstrip('0123456789').translate(DUZE))
        forms=[ekle(power,p) for p in patterns]
        if not sep and raw in forms:
            return {}
        return dict(yazilan=match[0],oneri=[s+v+extra for v in dict.fromkeys(forms)],
                    son_sozcuk=power,neden='Ek, üssün okunuşuna uyar ve kesmeyle ayrılmaz.')
    if not sep and 'DAn' in patterns:
        repair=us_kaybi(match,tail)
        if repair:
            return repair
    reading=okunan(s)
    if not reading:
        return
    last=reading.split()[-1]
    sign='’' if '’' in sep else "'"
    forms=list(dict.fromkeys(ekle(last,p) for p in patterns))
    # Alıntılarda virgül binlik ayıracı olarak da kullanılabilir. Örneğin
    # "30,000'den fazla" ifadesi "otuz binden fazla" diye okunabilir.
    if re.fullmatch(r'[1-9][0-9]{0,2}(?:,[0-9]{3})+',s):
        grouped=oku(s.replace(',',''))
        if grouped:
            other=[ekle(grouped,p) for p in patterns]
            if tail in other:
                reading=grouped
                last=reading.split()[-1]
                forms=other
            elif tail not in forms and set(forms)!=set(other):
                # Birden fazla okuma öneriyi değiştiriyor.
                return
    def harf(v):
        return v.replace('i','İ').replace('ı','I').upper() if raw.isupper() else v
    forms=[harf(v) for v in forms]
    if raw not in forms and not patterns[0].startswith('Ş'):
        other=diger_okunus(match)
        if other:
            word,why=other
            variants=[harf(ekle(word,p)) for p in patterns]
            if raw in variants and len(sep)==1 and sep in KESME and not extra:
                return dict(yazilan=match[0],okunus=word,neden=why)
            forms=list(dict.fromkeys(forms+variants))
            if raw in variants:
                last=word
    reasons=[]
    if patterns[0].startswith('Ş'):
        if not s.isdigit():
            return
        reasons.append('Üleştirme sayısı yazıyla yazılır.')
        spoken=reading[:-1]+'d' if last=='dört' else reading
        suggestions=[spoken+forms[0].lower()]
    else:
        if not sep:
            reasons.append('Rakamla ek arasına kesme işareti gerekir.')
        elif '.' in sep:
            reasons.append('Sıra eki kesmeyle yazılırken nokta kullanılmaz.')
        elif sep not in KESME:
            if len(sep)>1:
                reasons.append('Kesmenin iki yanında boşluk bırakılmaz.')
            else:
                reasons.append('Kesme işaretinin biçimini kontrol edin.')
        if extra:
            reasons.append('Ekten sonra sözcükle arasına boşluk gerekir.')
        if raw not in forms and not extra and sep!='.':
            if patterns[0].startswith('JncI'):
                reasons.append('Sıra eki sayının son sesine uymuyor.')
            elif tail[0] in 'dt' and forms[0][0].lower() in 'dt' and tail[0]!=forms[0][0].lower():
                reasons.append('Ek başındaki d/t sesini sayının son ünsüzüne göre seçin.')
            elif tail[0] in 'ysn' or forms[0][0].lower() in 'ysn':
                reasons.append('Ek başındaki kaynaştırma sesini ve ünlü uyumunu kontrol edin.')
            else:
                reasons.append('Ek sayının son ünlüsüne uymuyor.')
        if not reasons:
            return {}
        if raw in forms:
            forms=[raw]
        suggestions=[s+sign+form+extra for form in forms]
    return dict(yazilan=match[0],oneri=suggestions,son_sozcuk=last,neden=' '.join(reasons))


def metinler(d,q,a):
    messages=d.get('messages')
    if isinstance(messages,list):
        for j,m in enumerate(messages,1):
            if isinstance(m,dict) and m.get('role') in ('user','assistant'):
                yield j,m['role'],m.get('content')
    else:
        yield None,'user',q
        yield None,'assistant',a


def check(d,q,a):
    count=0
    issues=[]
    exceptions=[]
    for j,role,text in metinler(d,q,a):
        if not isinstance(text,str) or not DEGER.search(text):
            continue
        if text.lstrip().startswith(('[','{')):
            try:
                if isinstance(json.loads(text), (dict,list)):
                    continue
            except (ValueError,RecursionError):
                pass
        label='yanıt' if role=='assistant' else 'soru'
        start=BAGLAM.search(text) if role=='user' else None
        stop=SORU.search(text,start.end()) if start else None
        # Maskeyi aynı uzunlukta tutarak konumu özgün metin içinde göster.
        plain=ATLA.sub(lambda m:' '*len(m[0]),text)
        for match in ADAY.finditer(plain):
            result=denetle(match)
            if result is None:
                continue
            count+=1
            if not result:
                continue
            source=label
            if start and start.end()<=match.start() and (not stop or match.start()<stop.start()):
                source='bağlam'
            result.update(alan=source,ileti=j,konum=match.start()+1)
            if 'okunus' in result:
                exceptions.append(result)
            else:
                issues.append(result)
    if count:
        detail=dict(denetlenen=count,bulgular=issues)
        if exceptions:
            detail['istisnalar']=exceptions
        if not issues:
            note=f' {len(exceptions)} kullanım bağlamdaki okunuşa uyuyor.' if exceptions else ''
            return 'gecti',f'{count} sayı eki denetlendi. Yazım uyarısı yok.'+note,detail
        first=issues[0]
        why=f"{count} sayı ekinde {len(issues)} uyarı. {first['yazilan']} → {' veya '.join(first['oneri'])}"
        return 'incele',why,detail
