"""Üç Python işlevi ailesi için sınırlı ve yürütmesiz AST karşılaştırması."""
import ast
import keyword
import re
import warnings

from .ortak import Result, require

NAME = r'([a-zA-Z][a-zA-Z_0-9]{0,63})'
SHIFT = re.compile(
    r'ASCII harflere (\d{1,4}) kaydırmalı Sezar şifrelemesi uygulayan, büyük/küçük harfi '
    r'koruyan ve diğer karakterleri değiştirmeyen \x60'+NAME+
    r'\(text\)\x60 adında bir Python fonksiyonu yazın\.')
GAME = re.compile(
    r"1['’]den n['’]e kadar sayılar için metin listesi döndüren \x60"+NAME+
    r'\(n\)\x60 adında bir Python fonksiyonu yazın; '
    r'([1-9]\d{0,3}) sayısının katları "(\w{1,40})", '
    r'([1-9]\d{0,3}) sayısının katları "(\w{1,40})", ikisinin de katları "(\w{1,80})" olsun\.')
WINDOW = re.compile(
    r'Her defasında bir adım ilerleyen ([1-9]\d{0,3}) elemanlı bir pencereyle hareketli ortalamaları '
    r'hesaplayan \x60'+NAME+r'\(values\)\x60 adlı bir Python fonksiyonu yazın\. '
    r'Ortalamaları liste olarak döndürün\. Listede \1 elemandan az değer varsa boş liste döndürün\.')
FENCE = chr(96)*3


def specification(title, name, expected, function, tests, numbers, combined=None):
    # İşlev adı referansın kullandığı bir yerleşik adı gölgelememeli.
    require(not keyword.iskeyword(name) and name not in
            {'range','len','sum','str','list','abs','chr','ord'})
    return Result('Python işlevi · '+title, name+' · '+expected,
                  'İşlev ve örnek testlerin söz dizimi ağaçları karşılaştırıldı.',
                  'function',steps=(function,tests,numbers,combined))


def solve(q):
    """Yalnızca tam soru kalıbından beklenen işlevi ve testleri oluştur."""
    if m := SHIFT.fullmatch(q):
        k, name = int(m[1]),m[2]
        return specification('Sezar kaydırması',name,f'ASCII, {k} adım',f"""
def {name}(text):
    out = []
    for c in text:
        if 'a' <= c <= 'z':
            out.append(chr((ord(c) - 97 + {k}) % 26 + 97))
        elif 'A' <= c <= 'Z':
            out.append(chr((ord(c) - 65 + {k}) % 26 + 65))
        else:
            out.append(c)
    return ''.join(out)
""",f"""
assert {name}('') == ''
assert {name}('a') == chr((0+{k})%26+97)
assert {name}('Hi!')[2] == '!'
assert {name}('Z').isupper()
""",(k,26))
    if m := GAME.fullmatch(q):
        name,left,a,right,b,both = m.groups()
        x,y = int(left),int(right)
        # Tek bölen testlerinde diğer koşulun da sağlanması çelişki yaratır.
        require(x%y and y%x and a+b==both)
        return specification('Katlara göre metin',name,f'{x} → {a}, {y} → {b}, ikisi → {both}',f"""
def {name}(n):
    result = []
    for i in range(1,n+1):
        word = ''
        if i % {x} == 0:
            word += {a!r}
        if i % {y} == 0:
            word += {b!r}
        result.append(word or str(i))
    return result
""",f"""
assert {name}(1) == ['1']
assert {name}({x})[-1] == {a!r}
assert {name}({y})[-1] == {b!r}
assert {name}({x}*{y})[-1] == {both!r}
assert len({name}(50)) == 50
""",(x,y),both)
    if m := WINDOW.fullmatch(q):
        k,name = int(m[1]),m[2]
        # Örnek test, on elemanlı listede en az bir ortalama bekliyor.
        require(k<=10)
        return specification('Hareketli ortalama',name,f'pencere {k}, adım 1',f"""
def {name}(values):
    if len(values) < {k}:
        return []
    window = sum(values[:{k}])
    result = [window / {k}]
    for i in range({k},len(values)):
        window += values[i]-values[i-{k}]
        result.append(window / {k})
    return result
""",f"""
assert {name}([1]*{k}) == [1.0]
assert {name}([]) == []
assert len({name}(list(range(10)))) == 10 - {k} + 1
assert abs({name}(list(range(10)))[0] - sum(range({k}))/{k}) < 1e-9
""",(k,k))


def tree(source):
    """Kod yüklenmez. Uzunluk ve simge sınırları ayrıştırmadan önce uygulanır."""
    require(0<len(source)<=4096 and source.count('\n')<=96)
    require(len(re.findall(r'\w+|[^\s\w]',source))<=512)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',SyntaxWarning)
        node = ast.parse(source,mode='exec')
    return ast.dump(node,include_attributes=False)


def check(sol,a):
    function,tests,numbers,combined = sol.steps
    info = dict(sablon=sol.name,cozuldu=True,beklenen=sol.expected,
                yontem='statik_ast',calistirildi=False)
    def review(why):
        return 'incele',why+' Kod çalıştırılmadı.',info
    if not isinstance(a,str) or len(a)>16384:
        return review('İşlev yanıtı eksik veya uzunluk sınırının dışında.')
    parts = a.strip().replace('\r\n','\n').split(FENCE)
    if len(parts)!=5 or parts[0] or parts[4]:
        return review('İşlev ve örnek testler için iki ayrı Python bloğu bekleniyor.')
    try:
        for i,(label,expected) in enumerate((('İşlev',function),('Örnek testler',tests))):
            lang,_,code = parts[2*i+1].partition('\n')
            if lang.strip().lower() not in ('py','python','python3') or not code.endswith('\n'):
                return review(f'{label} bloğunun etiketi veya kapanışı geçersiz.')
            if tree(code)!=tree(expected):
                return review(f'{label} için beklenen yapıyla eşleşme yok. Alternatif çözümleri ayrıca inceleyin.')
        # Tanınan açıklamada sorudaki sayıları ve birleşik çıktı sözcüğünü de denetle.
        note = parts[2].strip()
        if re.search(r'[\x60()={}\[\];]|(?m:^\s*(?:import|from|def|class|assert)\b)',note):
            return review('İki blok arasında ek kod olabilecek metin var.')
        if note.removesuffix('Örnek testler').strip():
            if tuple(map(int,re.findall(r'\d+',note)))!=numbers:
                return review('Açıklamadaki sayılar beklenen parametrelerle eşleştirilemedi.')
            if combined is not None and re.findall(r'"([^"]+)"',note)!=[combined]:
                return review('Açıklamadaki birleşik çıktı sözcüğü doğrulanamadı.')
    except (SyntaxError,ValueError,OverflowError,RecursionError):
        return review('Python bloğu güvenle ayrıştırılamadı veya denetim sınırı aşıldı.')
    count = tests.count('assert ')
    info['test_sayisi'] = count
    info['okunan'] = f'İşlev gövdesi ve {count} örnek test beklenen yapıyla eşleşti.'
    return 'gecti',sol.name+' · '+sol.method+' Kod çalıştırılmadı.',info
