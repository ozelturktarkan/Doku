"""Ham biçim uyarısını kaynak metni değiştirmeden bağlamında sınar."""
import ast
import re

import araclar
import kalite
import veri

EK = (r"(?:[yn]?[aeıiuü]|[dt][ae](?:n|ki)?|n[dt][ae](?:n|ki)?|"
      r"n?[ıiuü]n|y?l[ae]|l[ae]r[ıi]?|l[ıiuü]k|[dt][ıiuü]r?|[ıiuü]n[ıiuü]|"
      r"[dt][ıiuü]rlar)\b")
DEVAM = re.compile(r"\b(?:tamamla\w*|devam\w*|continuation|complete)\b", re.I)
BASLANGIC = re.compile(r"['’]" + EK)
SON = re.compile(r"([^\W_]+)['’]?$")
NOKTALI = re.compile(r"\b(?:[A-ZÇĞİÖŞÜ]\w{0,4}\.)+['’]" + EK)
KOPUK = re.compile(r"(?:[)\]]\s*['’‘]|\b[A-ZÇĞİÖŞÜ]\w+['’][ \t]+)" + EK)
LISTE = re.compile(r'(?<!\S)([A-Ha-h](?:\.[ \t]?)?|\d{1,2}|i{1,3}|iv|v)(\))(?=\s|[a-zçğıöşüA-ZÇĞİÖŞÜ]|$)')
# Sadece işaretler maskelenir. Örneğin başlıktaki bozuk parantez hâlâ görülür.
KURALLAR = [
    (r"(?<!\S)(')(?!"+EK+r")[^\W\d_](?:[^'\n]{0,118}[^\W\d_])?(')(?="+EK+")", "Tek tırnaklı ifadeden sonra ek"),
    (r"(?<!\w)(')[^\W\d]\w{0,118}\d(')(?="+EK+")", "Rakamla biten alan adının eki"),
    (r"\$\{[^\W\d]\w*\}(['’])(?="+EK+")", "Şablon değişkeninin eki"),
    (r"""\b\d{1,3}°\s*[0-5]?\d(')\s*[0-5]?\d(?:[.,]\d+)?(")(?!\w)""", "Açıda dakika ve saniye"),
    (r"(„)[^„“’\n]+(“)", "Almanca tırnak çifti"),
    (r'(?<=[א-ת])(")(?=[א-ת])', "İbranice kısaltma işareti"),
    (r"(?<!\w)(')[A-Za-z]:\\[^'\n]*\\(')", "Tırnak içindeki Windows yolu"),
    (r'(?<!\w)(")[ \t]*[A-Za-z]:\\[^"\n]*\\(")', "Tırnak içindeki Windows yolu"),
    (r"""(?:tırnak(?: işareti)?\s*)\(\s*(')\s*veya\s*(")\s*\)""", "Örnek tırnak işaretleri"),
    (r"""tırnak\s*\(\s*"\s*(')\s*"\s*\)""", "Örnek tırnak işaretleri"),
    (r":-?(\))(?=\s|$)", "Gülümseme işareti"),
    (r'\b\d+(?:[.,]\d+)?(["”])(?=\s+(?:rack|disket|ekran|monitör|jant|inç)\b)', "İnç ölçüsü"),
    (r"\d\s*°(['’])(?="+EK+")", "Derece simgesinin eki"),
    (r"\d(?:[.,]\d+)?\s*(?:(?:milyon|milyar|bin|trilyon)\s+)?[$€£](['’])(?="+EK+")", "Para biriminin eki"),
    (r"\b[A-ZÇĞİÖŞÜ]\w+!(['’])(?="+EK+")", "Ünlemle biten özel adın eki"),
    (r"\b[A-Z]{1,12}[+*](['’])(?="+EK+")", "Bilimsel simgenin eki"),
    (r"\b[OΘΩ]\([a-zA-Z0-9 ()+*/^−-]{1,60}\)(['’])(?="+EK+")", "Karmaşıklık gösteriminin eki"),
    (r"\b([a-zA-Z])\s+(?:veya|ya da)\s+\1(')(?=\s|\))", "Değişkenin üst virgülü"),
    (r"\b[A-Z]\w+in(')(?= [A-Z][a-z]+\b)", "İngilizce sözcüğün kısaltılması"),
    (r"\b[ae]l-(')(?=\w)", "Arapça çeviri yazı"),
    (r"telaffuz:\s*\[(')(?=\w+\])", "Telaffuz gösterimi"),
    (r"\((?:\w+[âîû]|/[^/\n]+/\s+[\w-]+)(')\)", "Sözcüğün okunuşu"),
]
KURALLAR = [(re.compile(p), neden) for p,neden in KURALLAR]


def pair(d):
    msgs = d.get('messages')
    if isinstance(msgs,list):
        turns = [m for m in msgs if isinstance(m,dict) and m.get('role') in ('user','assistant')]
        if len(turns)>=2 and turns[-2]['role']=='user' and turns[-1]['role']=='assistant':
            return turns[-2].get('content'),turns[-1].get('content')
    return kalite.pair(d)


def cagrilar(s):
    """Yalnızca ayrıştırılan çağrının gövdesini ve gerçek metin argümanlarını ver."""
    for m in re.finditer(r'<tool_call>(.*?)</tool_call>',s,re.S):
        try:
            fn = araclar.function(veri.parse(m[1]), 'Çağrı')
            args = araclar.decode(fn.get('arguments'), 'Argümanlar')
        except (ValueError,RecursionError):
            continue
        if isinstance(args,dict):
            yield m,args


def girdiler(a):
    values=set()
    if isinstance(a,str) and '<tool_call>' in a:
        for _,args in cagrilar(a):
            try:
                values.update(v for _,v in veri.inspect_fields(args)
                              if isinstance(v,str) and 0<len(v)<=4096)
            except ValueError:
                continue  # Aşırı derin çağrıları araç denetimine bırak.
    return values


def aciklama_yarim(arac):
    fn = arac.get('function',arac)
    s = fn.get('description') if isinstance(fn,dict) else None
    return (isinstance(s,str) and s.rstrip().endswith((" '",' "'))
            and veri.check_text(s))


def maskele(s, notlar, girdiler=()):
    chars = list(s)
    def isaret(i,neden):
        chars[i]=' '
        notlar.add(neden)

    def bolum(m, grup, neden):
        chars[m.start(grup):m.end(grup)] = ' '*len(m[grup])
        notlar.add(neden)

    for m in re.finditer(r"<tools>(.*?)</tools>",s,re.S):
        try:
            tools = veri.parse(m[1])
        except (ValueError,RecursionError):
            continue
        if (isinstance(tools,list) and tools and
                all(isinstance(x,dict) and not aciklama_yarim(x) for x in tools)):
            bolum(m,1,"JSON olarak okunan araç tanımı")
    for m,_ in cagrilar(s):
        bolum(m,1,"JSON olarak okunan araç çağrısı")
    if girdiler:
        # Bozuk dizge bizzat test girdisi olabilir. Yalnızca iki tırnak
        # arasındaki birebir aynı değeri ört, çevresindeki metni denetle.
        for m in re.finditer(r'"([^"\n]{1,4096})"|“([^”\n]{1,4096})”',s):
            if m[m.lastindex] in girdiler and veri.check_text(m[m.lastindex]):
                bolum(m,m.lastindex,"Çağrıda aynen kullanılan alıntılı girdi")
    for m in re.finditer(r"\b\d+\]\](['’])(?="+EK+")",s):
        isaret(m.start(1),"Sayısal matristen sonraki ek")
    for m in re.finditer(r"(?i)```(?:python3?|py)[ \t]*\r?\n(.{1,65536}?)```",s,re.S):
        try:
            ast.parse(m[1])
        except (ValueError,SyntaxError,RecursionError,OverflowError):
            continue
        bolum(m,1,"Sözdizimi doğrulanan Python bloğu")
    for m in re.finditer(r"(?<!`)`([^`\n]{1,1000})`(?!`)",s):
        if not re.search(r"""\b[fr]['"]""",m[1],re.I):
            continue
        try:
            ast.parse(m[1].strip())
        except (ValueError,SyntaxError,RecursionError,OverflowError):
            continue
        bolum(m,1,"Sözdizimi doğrulanan satır içi Python")
    s = ''.join(chars)
    for pattern,neden in KURALLAR:
        for m in pattern.finditer(s):
            for i,char in enumerate(m.groups(),1):
                if char in ("'",'’','"', '”', '„','“',')'):
                    isaret(m.start(i),neden)

    # Bir seçenek dizisinin ortasındaki B) de geçerlidir. (A) ve 2 + 3) değildir.
    onceki = ''
    for m in LISTE.finditer(s):
        on = s[max(0,m.start()-80):m.start()].rstrip(' \t')
        kod = m[1].strip('. ')
        sira = ('i','ii','iii','iv','v')
        ardil = (onceki.isdigit() and kod.isdigit() and int(kod)==int(onceki)+1
                 or len(onceki)==len(kod)==1 and kod.isalpha() and ord(kod)==ord(onceki)+1
                 or onceki in sira and kod in sira and sira.index(kod)==sira.index(onceki)+1)
        if not on or on[-1] in '\n:;?.!' or ardil:
            isaret(m.start(2),"Liste veya seçenek işareti")
            onceki = kod
    return ''.join(chars)


def kontrol(d,q,a,err):
    notlar = set()
    birlesik = None
    if isinstance(q,str) and isinstance(a,str) and DEVAM.search(q[:160]):
        son = SON.search(q)
        if son and (BASLANGIC.match(a) or q.endswith(("'",'’')) and re.match(EK,a)):
            if son[1][0].isupper() or son[1][0].isdigit():
                birlesik = q+a
            elif BASLANGIC.match(a):
                return 'incele','Devam metninde küçük harfli sözcükten sonraki kesmeyi inceleyin. '+err
        elif veri.check_text(q) and veri.check_text(a):
            birlesik = q+a
    if birlesik is not None:
        # Sadece son kullanıcı ve asistan iletisi birlikte ele alınır.
        if not veri.check_text(maskele(birlesik,notlar)):
            notlar.add("Soru ve yanıt birlikte okunduğunda tamamlanan ifade")
        else:
            birlesik = None
            notlar.clear()
    for path,t in veri.inspect_fields(d):
        if not isinstance(t,str):
            continue
        if birlesik is not None and (t is q or t is a):
            continue
        if not veri.check_text(t):
            continue
        temiz = maskele(t,notlar,girdiler(a) if t is q else ())
        if m := KOPUK.search(temiz):
            return 'incele',f'{path} · Ek sözcükten ayrılmış olabilir · karakter {m.start()+1}'
        kalan = veri.check_text(temiz)
        if kalan:
            if NOKTALI.search(temiz):
                return 'incele',path+' · Noktalı ad veya kısaltmanın ekini inceleyin. '+kalan
            return 'incele',path+' · '+kalan
    if not notlar:
        return 'incele',err
    return 'gecti','Bağlamda doğrulandı. '+', '.join(sorted(notlar))+'.',{'istisnalar':sorted(notlar)}
