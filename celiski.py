"""Türkçe düz yazıda karşıt iddia adayları. Doğru tarafı seçmez."""
import re
from metin import lower

# Nokta ve tırnak farkları aynı soruyu gizlemesin. Sayı ve işlemleri koru.
QUESTION = re.compile(r'\d+(?:[.,]\d+)*|\w+|[+−*/×÷=<>%\-]')
WORD = re.compile(r'\w+')
SENTENCE = re.compile(r'[^.!?;\n]+')
NO = re.compile(r'değil(?:dir|ler|lerdir|di|diler|miş|mişler)?$')
IGNORE = {'bir','bu','şu','o','ile','ve','veya','da','de','ise','olarak','için',
          'olan','mi','mı','mu','mü','en','çok','göre','her','daha','gibi','birçok',
          'hem','aslında','ancak','hayır','evet'}
OPPOSITES = (
    ('var vardır mevcut mevcuttur bulunur bulunmaktadır bulunuyor',
     'yok yoktur bulunmaz bulunmamaktadır bulunmuyor'),
    ('doğru doğrudur', 'yanlış yanlıştır'),
    ('evet', 'hayır'),
    ('mümkün mümkündür', 'imkansız imkânsız imkansızdır imkânsızdır'),
    ('artar artıyor artmaktadır', 'azalır azalıyor azalmaktadır'),
    ('açık açıktır', 'kapalı kapalıdır'),
    ('geçerli geçerlidir', 'geçersiz geçersizdir'),
)
POLAR = {w:(group,sign) for group,forms in enumerate(OPPOSITES)
         for sign,form in enumerate(forms) for w in form.split()}
NUMBER = re.compile(r'(?<!\w)[-−+]?\d+(?:[.,]\d+)*(?!\w)')
UNKNOWN = re.compile(r'\b(?:belirtilm|bahsedilm|açıklanm|bilinm|verilme)[a-zçğıöşü]+'
                     r'|\bbilgi (?:yok|bulunm)|\byeterli bilgi\b|\bmetin(?:de|lerde) (?:yok|bulunm)')


def question(text):
    return tuple(QUESTION.findall(lower(text)))


def stem(word):
    # Yalnızca karşılaştırma için bildirme eklerini kaldır.
    return re.sub(r'(?<=\w)[dt][ıiuü]r$', '', word) if len(word)>5 else word


def claims(text):
    """Cümleler arası olumsuzluk taşınmaz. Yan yana söylenen karşıtlıklar elenir."""
    items = []
    for part in SENTENCE.findall(text):
        words = WORD.findall(lower(part))
        if not words:
            continue
        terms = {stem(w) for w in words if w not in IGNORE and not NO.fullmatch(w)}
        signs = {}
        for k,w in enumerate(words):
            if w in POLAR:
                key,sign = POLAR[w]
                if key == 2 and k != 0:
                    continue
                if k+1<len(words) and NO.fullmatch(words[k+1]):
                    sign ^= 1
                signs.setdefault(key,set()).add(sign)
        items.append((part.strip(),words,terms,signs))
    return items


def opposite(left,right,exact):
    for s,ws,x,ps in left:
        for t,wt,y,pt in right:
            shared = x & y
            # Tek sözcüklü Evet/Hayır gibi yanıtlar yalnız aynı soru için anlamlı.
            for key in ps.keys() & pt.keys():
                if len(ps[key])!=1 or len(pt[key])!=1 or ps[key]==pt[key]:
                    continue
                if (exact and (key==2 or min(len(ws),len(wt))<=2 or shared)) or len(shared)>=3:
                    return 'Karşıt ifadeler',s,t
            if len(shared)<(1 if exact else 3):
                continue
            for words,other,opposite_words in ((ws,y,wt),(wt,x,ws)):
                for i,w in enumerate(words):
                    if NO.fullmatch(w) and i:
                        # “geçirgen yapıda değildir” ↔ “yapısı geçirgendir”
                        focus = {stem(z) for z in words[max(0,i-2):i] if z not in IGNORE}
                        if focus & other and not any(NO.fullmatch(z) for z in opposite_words):
                            return 'Olumlu ve olumsuz ifade',s,t
                    match = re.fullmatch(r'(.{3,}?)(?:m[ıiuü]yor|m[ae]z|m[ae]m[ae]kt[ae](?:dır|dir)?)',w)
                    if match and any(match[1]+ending in other for ending in
                                     ('ar','er','ır','ir','ur','ür','r','ıyor','iyor','uyor','üyor','makta','mekte')):
                        return 'Karşıt fiiller',s,t
    return None


def conflict(a,b,same_question):
    if a==b:
        return None
    x,y=lower(a),lower(b)
    if x==y or UNKNOWN.search(x) or UNKNOWN.search(y):
        return None
    if same_question:
        # Tek ve karşılaştırılabilir bir değer. Farklı birim, tarih dizisi,
        # birden çok sayı veya 1.000/1000 gibi belirsiz gösterimleri ele.
        left,right=NUMBER.findall(x),NUMBER.findall(y)
        if len(left)==len(right)==1 and left!=right:
            def frame(s):
                return ' '.join(NUMBER.sub('#',s).strip(' .!?').split())
            if (frame(x)==frame(y) and all(re.fullmatch(r'\d{1,20}',n) for n in left+right)
                    and int(left[0])!=int(right[0])):
                return 'Aynı soruda farklı sayı',a,b
    return opposite(claims(a),claims(b),same_question)
