"""JSON onarım sorularını kaynak metinden denetler. Girdiyi çalıştırmaz."""
from collections import Counter
from decimal import Decimal, InvalidOperation
import json
import re

from veri import dump, invalid_constant, unique_object

# Yalnızca yönergeyi tanı. İçerikte örneğin "yalnızca JSON" yazabilir.
ONAR = re.compile(r'\b(?:düzelt\w*|onar\w*)\b', re.I)
ACIKLA = re.compile(r'\b(?:değişiklik\w*|düzeltmeleri|açıkla\w*)\b', re.I)
SADE = re.compile(r'\b(?:yalnızca|sadece)\s+(?:düzeltilmiş\s+|onarılmış\s+)?json\b', re.I)
BLOK = re.compile(r'```json[ \t]*\n(.*?)\n[ \t]*```[ \t]*(?:\n(.*))?', re.S | re.I)
MADDE = re.compile(r'(?:[-*•]|\d+[.)])\s+(.+)')
TURLER = {
    'son_virgul': 'Sondaki fazla virgül kaldırıldı.',
    'tek_tirnak': 'Tek tırnaklar çift tırnakla değiştirildi.',
    'eksik_virgul': 'İki öğe arasındaki eksik virgül eklendi.',
    'yorum': "JSON'da izin verilmeyen yorum satırı kaldırıldı.",
    'anahtar': 'Anahtarlar çift tırnak içine alındı.',
    'python': 'Python sabitleri (True/False/None) true/false/null ile değiştirildi.',
}


def istek(q):
    if not isinstance(q,str) or 'json' not in q[:400].lower():
        return None
    header,_,source=q.strip().partition('\n')
    if 'json' not in header.lower() or not ONAR.search(header):
        return None
    if SADE.search(header):
        mode='sade'
    elif ACIKLA.search(header) and re.search(r'\bkod blo[ğk]',header,re.I):
        mode='aciklamali'
    else:
        return None
    source=source.strip().replace('\r\n','\n')
    fence=BLOK.fullmatch(source)
    if fence and not fence[2]:
        source=fence[1]
    return mode,source


def oku(s):
    # 1, 1.0 ve true farklı türlerdir. Ondalıklı sayıları yuvarlamadan karşılaştır.
    return json.loads(s,object_pairs_hook=unique_object,parse_constant=invalid_constant,
                      parse_float=Decimal)


# Tırnaklı metni tek parça al. Dizge içindeki //, None, virgül vb. korunur.
TOKEN = re.compile(r"""
    (?P<space>\s+)|(?P<comment>//[^\n]*)|
    (?P<string>"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')|
    (?P<word>[^\W\d]\w*)|(?P<number>-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)|
    (?P<mark>[\[\]{},:])
""",re.X)
SABIT = {'True':'true','False':'false','None':'null'}


def onar(source):
    """Yalnızca tanınan altı işlemi uygula. Çıktıyı tekrar katı JSON olarak oku."""
    if len(source)>262144:
        raise ValueError('Onarım girdisi 262.144 karakter sınırını aşıyor.')
    tokens=[]
    changes=Counter()
    pos=0
    while pos<len(source):
        m=TOKEN.match(source,pos)
        if not m:
            raise ValueError(f'Girdide tanınmayan yazım · karakter {pos+1}')
        if m.lastgroup=='comment':
            changes['yorum']+=1
        elif m.lastgroup!='space':
            tokens.append(m)
        pos=m.end()

    pieces=[]
    end=False
    for i,t in enumerate(tokens):
        value=t[0]
        following=tokens[i+1][0] if i+1<len(tokens) else None
        if value==',' and following in ('}',']'):
            if not end:
                raise ValueError('Virgülden önce bir değer bulunamadı.')
            changes['son_virgul']+=1
            continue
        if end and (t.lastgroup!='mark' or value in ('{','[')):
            if t.start()==tokens[i-1].end():
                raise ValueError('Bitişik değerler güvenle ayrılamadı.')
            changes['eksik_virgul']+=1
            pieces.append(',')
        if t.lastgroup=='word':
            if following==':':
                value=dump(value)
                changes['anahtar']+=1
            elif value in SABIT:
                value=SABIT[value]
                changes['python']+=1
            elif value not in ('true','false','null'):
                raise ValueError('Değer türü belirlenemedi.')
        elif t.lastgroup=='string' and value.startswith("'"):
            # Belirsiz kaçışları dönüştürürken değer tahmin etme.
            if '\\' in value:
                raise ValueError('Tek tırnak içindeki kaçış dizisi ayrıca incelenmeli.')
            value=dump(value[1:-1])
            changes['tek_tirnak']+=1
        pieces.append(value)
        end=t.lastgroup!='mark' or value in ('}',']')
    obj=oku(''.join(pieces))
    if not changes:
        raise ValueError('Girdi zaten geçerli JSON.')
    return obj,changes


def fark(expected,actual,path='$'):
    if type(expected) is not type(actual):
        return path+' · tür değişmiş'
    if isinstance(expected,dict):
        if expected.keys()!=actual.keys():
            return path+' · alan eksik veya fazla'
        for key,value in expected.items():
            label=key if len(key)<=64 and key.isidentifier() else '[alan]'
            err=fark(value,actual[key],path+'.'+label)
            if err:
                return err
    elif isinstance(expected,list):
        if len(expected)!=len(actual):
            return path+' · dizi uzunluğu değişmiş'
        for i,(a,b) in enumerate(zip(expected,actual)):
            err=fark(a,b,path+f'[{i}]')
            if err:
                return err
    elif expected!=actual:
        return path+' · değer değişmiş'


def duzelt_yazi(s):
    # True ile true ayrımını açıklamada da koru.
    s=' '.join(s.split()).rstrip('.').replace('’',"'")
    return s[:1].replace('İ','i').lower()+s[1:]


ACIKLAMALAR={duzelt_yazi(s):k for k,s in TURLER.items()}


def maddeler(text):
    lines=[s.strip() for s in text.splitlines() if s.strip()]
    if lines and duzelt_yazi(lines[0])=='değişiklikler:':
        lines.pop(0)
    if not lines:
        raise ValueError('Kod bloğundan sonra değişiklik listesi eksik.')
    found=[]
    for i,line in enumerate(lines,1):
        m=MADDE.fullmatch(line)
        if not m:
            raise ValueError(f'Liste dışında metin var veya {i}. madde işareti eksik.')
        tag=ACIKLAMALAR.get(duzelt_yazi(m[1]))
        if not tag:
            raise ValueError(f'{i}. açıklama bilinen onarımlarla eşleştirilemedi.')
        found.append(tag)
    return found


def kontrol(request,answer):
    mode,source=request
    details={'onarim':mode}
    def incele(reason):
        return 'incele',reason,details

    if mode=='sade' and isinstance(answer,(list,dict)):
        try:
            answer=dump(answer)
        except (ValueError,RecursionError):
            return incele('JSON nesnesi yazılamadı.')
    if not isinstance(answer,str) or not answer.strip():
        return incele('JSON onarım yanıtı eksik.')
    raw=answer.strip().replace('\r\n','\n')
    if mode=='aciklamali':
        block=BLOK.fullmatch(raw)
        if not block or not block[2] or '```' in block[2]:
            return incele('Tek bir JSON kod bloğu ve ardından değişiklik listesi bekleniyor.')
        raw=block[1]
    elif raw.startswith('```'):
        return incele('Yalnızca düzeltilmiş JSON istendi. Kod bloğu kullanılmamalı.')
    try:
        actual=oku(raw)
    except (ValueError,InvalidOperation,RecursionError) as exc:
        return incele(f'Yanıt tek bir geçerli JSON olarak okunamadı. {exc}')
    try:
        expected,changes=onar(source)
        different=fark(expected,actual)
    except (ValueError,InvalidOperation,RecursionError) as exc:
        return incele(f'Kaynak otomatik doğrulanamadı. {exc}')
    details['degisiklikler']=[TURLER[k] for k in changes]
    if different:
        return incele('Onarılan girdi ile yanıt farklı. '+different)
    if mode=='sade':
        return 'gecti','Yalnızca JSON döndürüldü. Onarımda alanlar, türler ve değerler korundu.',details
    try:
        listed=maddeler(block[2])
    except ValueError as exc:
        return incele(str(exc))
    if Counter(listed)!=Counter(changes.keys()):
        return incele('Açıklama listesinde eksik, fazla veya yinelenen onarım var.')
    details['dogrulanan_madde']=len(listed)
    return 'gecti',f'JSON onarımı kaynakla eşleşti. {len(listed)} açıklama maddesi doğrulandı.',details
