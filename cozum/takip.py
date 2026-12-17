"""Önceki sorunun girdilerinden türetilebilen takip açıklamalarını sına.

Metni çalıştırma. Hesaplanan sayılara ek olarak konuya özgü kanıt ara.
Bilinmeyen değişiklik, eksik dayanak ve çelişkide kararı kullanıcıya bırak.
"""
import itertools
import math
import re
from fractions import Fraction as F

from metin import lower

NUMBER = r'\d+(?:[.,/]\d+)?'
TOKEN = re.compile(NUMBER)
TERM = rf'(?:\(-?{NUMBER}\)|-?\d+(?:[.,]\d+)?)'
# Yalnızca tam, sayısal ve sınırlı eşitlikler. Cebir ayrıca denetlenir.
EXPR = rf'{TERM}(?:[ \t]*[+*/×÷-][ \t]*{TERM}){{0,12}}'
EQUALITY = re.compile(rf'(?<![\w()/.,])({EXPR})[ \t]*=[ \t]*(?={TERM})')
REQUEST = re.compile(r'neden|niye|nasıl|anlama|anlayama|anlat|açıkl|örne|göster|karıştır|nerede|'
                     r'nereden|hesapla|bulabilir|yeter|yetmiyor|yazarsam|kolay|ayrıntı|'
                     r'basit|formül|ayrı say|yuvarla|değişir mi|doğru mu|hata|olsaydı')
CHANGE = re.compile(r'olsaydı|olursa|değiştir|yer değiştir|yerine|artırırsak|azaltırsak|yeni (?:soru|problem)')
SUBJECTS = [re.compile(r'\b(?:'+p+r')') for p in (
    'kök|denklem|diskriminant|x[²’\x27]|√', 'indirim|fiyat|kasada', 'bilye|kırmızı|çekiliş',
    'gün(?:ü|de|den|\\b)|işi\\b|işin\\b', 'yıl|yaş', 'oranları|paylar|paylaştır',
    'servis|yemek|menü', 'görev|komite', 'yarış|derece|madalya|sporcu', 'kitap|rafta',
    'yuvarla|ondalık', 'üretim|yüzde', 'üçgen', 'dikdörtgen', 'alanı', 'çevre')]


def number(s):
    return F(s.replace(',', '.'))


def expression(s):
    """Dört işlemi öncelik sırasıyla, tam kesirlerle uygula."""
    s = s.replace(' ', '').replace('\t', '')
    parts = re.findall(r'\(-?\d+(?:[.,]\d+)?(?:/\d+)?\)|\d+(?:[.,]\d+)?|[+*/×÷-]', s)
    if len(parts) > 64 or ''.join(parts) != s:
        raise ValueError
    op = '+'
    total = term = F(0)
    for item in parts:
        if item in ('+', '-', '×', '÷', '/', '*'):
            op = item
            continue
        v = number(item.strip('()'))
        if op in ('+', '-'):
            total += term
            term = v if op == '+' else -v
        else:
            term = term*v if op in ('×', '*') else term/v
    return total + term


def equations(text):
    found = []
    for m in EQUALITY.finditer(text):
        # x − 5 = 0 ifadesinin yalnız "5 = 0" kısmını eşitlik olarak alma.
        if text[:m.start()].rstrip().endswith(('+','-','×','*','/','÷','²')):
            continue
        rhs = re.match(EXPR, text[m.end():])
        end = m.end()+rhs.end()
        if text[end:end+1] in ('x', '²', ')', '%'):
            continue
        x, y = expression(m[1]), expression(rhs[0])
        if x != y:
            raise ValueError('Eşitliğin iki tarafı farklı · '+text[m.start():end][:100])
        found.append(y)
    return found


def anchors(n, words):
    """Türkçede küçük miktarlar yazıyla da ifade edilebilir."""
    names = ('sıfır','bir','iki','üç','dört','beş','altı','yedi','sekiz','dokuz','on')
    return 0 <= n < len(names) and re.search(rf'\b{names[n]}\b', words)


class Evidence:
    def __init__(self, source, question, answer):
        self.source = lower(source)
        self.original = answer
        self.q = lower(question).replace('−','-')
        self.a = lower(answer).replace('−','-')
        self.nums = set(map(number, TOKEN.findall(self.a)))
        self.asked = set(map(number, TOKEN.findall(self.q)))
        self.equal = equations(self.a)
        self.allowed = set()
        self.key = ''

    def expect(self, values, detail):
        self.allowed.update(abs(x) for x in values)
        self.key = detail

    def has(self, *values):
        return all(abs(x) in self.nums for x in values)

    def topic(self, pattern):
        return re.search(pattern, self.a) is not None

    def need(self, valid, message='Açıklama için yeterli sayısal dayanak bulunamadı.'):
        if not valid:
            raise ValueError(message)

    def finish(self, previous):
        self.need(self.key and self.nums and REQUEST.search(self.q),
                  'Takip isteği veya dayanağı tanınamadı.')
        # Soruda yeni bir konuya geçildiyse eski sayıları taşımak yeterli olmaz.
        context = self.source+' '+lower(previous)+' '+self.a
        self.need(all(not p.search(self.q) or p.search(context) for p in SUBJECTS),
                  'Takip isteğinin konusu açıklamayla eşleşmiyor.')
        extra = (self.nums | self.asked) - self.allowed
        if extra:
            raise ValueError('Önceki soruyla ilişkilendirilemeyen değer · '+str(min(extra)))
        self.need(not self.topic(r'\b(?:sonuç|cevap|yanıt)\s*[:=]|\b(?:sonuç|cevap) yanlış|'
                                 r'\bçözüm yok\b|\bçelişki var\b'),
                  'Yeni bir sonuç bildirildi. Önceki çözümle karşılaştırın.')
        if 'x²' not in self.source:
            self.need(not self.topic(r'(?<!\w)-\d'),'Negatif değer bu açıklamada doğrulanamadı.')


def counting(x, n, k):
    x.need(1 <= k <= n <= 100)
    c, p, f = math.comb(n,k), math.perm(n,k), math.factorial(k)
    x.expect({n,k,n-k,c,p,f, *range(1,k+1), *range(n-k+1,n+1)},
             f'{c} seçim × {f} sıra = {p} diziliş.')
    x.need(x.topic('seç|diziliş|sıra|grup|çift|derece|görev|dağılım|komite|finalist'))
    x.need(not re.search(r'\b\d+ (?:kitap|yemek|kişi|sporcu) (?:daha|ekle)',x.q))
    # Bir grup için tüm sıralamalar veya geride kalacak çiftler listelenmişse kümeyi karşılaştır.
    labels = re.findall(r'\b[A-Z]{2,8}\b',x.original)
    if labels:
        if len(labels[0]) == k and k <= 6:
            expected = itertools.permutations('ABCDEFGHIJKLMNOPQRSTUVWXYZ'[:k])
        elif n-k == 2 and n <= 26 and len(labels[0]) == 2:
            expected = itertools.combinations('ABCDEFGHIJKLMNOPQRSTUVWXYZ'[:n],2)
        else:
            raise ValueError
        x.need(sorted(labels)==sorted(''.join(z) for z in expected),'Listelenen seçimler eksik veya yinelenmiş.')
    # Yerler sırayla dolduruluyorsa her adımda bir aday eksilmeli.
    for seq in re.findall(r'\b\d+(?:, \d+)+(?: ve \d+)?\b|\b\d+(?: × \d+){2,}',x.a):
        terms = list(map(int,re.findall(r'\d+',seq)))
        if len(terms)>=3:
            x.need(terms[0] in (n,n-1,k,k-1) and terms==list(range(terms[0],terms[0]-len(terms),-1)),
                   'Seçenek sayıları beklenen sırada azalmıyor.')
    for v in re.findall(r'ikinci \w+ için (\d+) seçenek',x.a):
        x.need(int(v) in (n-1,k-1))
    groups = x.has(c) and (x.has(p) or x.has(f) or c in x.equal or labels)
    orders = x.has(p) and x.has(f) and (x.has(n) or anchors(n,x.a))
    complement = n == k+1 and x.has(c) and x.topic('kenara|kalan|ele[nm]') and (x.has(k) or anchors(k,x.a))
    x.need(groups or orders or complement)
    for value in re.findall(r'(\d+) (?:farklı )?(?:diziliş|sıralama|madalya dağılımı|atama)\b',x.a):
        x.need(int(value) in (p,f),'Diziliş sayısı seçimle uyuşmuyor.')


def expansion(x):
    """(x + u)(x + v) = x² + … biçimindeki özdeşliğin tüm ara eşitlikleri."""
    for factors,tail in re.findall(r'(\(x [+-] \d+\)\s*\(x [+-] \d+\))\s*=\s*(x²[^\n]*)',x.a):
        u,v = map(int,re.findall(r'[+-]\d+',factors.replace(' ','')))
        for poly in tail.replace(' ','').rstrip('.').split('='):
            x.need(re.fullmatch(r'x²(?:[+-]\d+x)*[+-]\d+',poly))
            linear = sum(map(int,re.findall(r'([+-]\d+)x',poly)))
            constant = int(re.search(r'[+-]\d+$',poly)[0])
            x.need((linear,constant)==(u+v,u*v),'Çarpanların açılımı eşitliğin diğer tarafıyla uyuşmuyor.')


def roots(x, one, b, c):
    delta = b*b - 4*c
    h = math.isqrt(delta)
    r,s = F(-b-h,2),F(-b+h,2)
    x.need(one==1 and h*h==delta)
    x.expect({0,1,2,r,s,b,c,delta,h}, f'Kökler {r} ve {s}. Toplam {r+s}, çarpım {r*s}.')
    expansion(x)
    for v in re.findall(r'(?:sabit terim|çarpım(?:ı|ları)) (-?\d+)',x.a):
        x.need(int(v)==c,'Çarpım sabit terime eşit olmalı.')
    for v in re.findall(r'(?:,\s*toplam(?:ı|ları)) (-?\d+)',x.a):
        x.need(int(v)==b)
    for v in re.findall(r'(-?\d+)[’\x27]\w+ pozitif çarpan',x.a):
        x.need(int(v)==abs(c))
    for v in re.findall(r'soruda (-?\d+)x',x.a):
        x.need(int(v)==b)
    for i,j in re.findall(r'(-?\d+) ve (-?\d+) bu iki koşul',x.a):
        x.need(int(i)+int(j)==b and int(i)*int(j)==c)
    for i,j in re.findall(r'değerler (-?\d+) ve (-?\d+)',x.a):
        x.need({int(i),int(j)}=={r,s})
    for v in re.findall(r'\bx ([+-] \d+) (?:veya|sıfır)',x.a):
        x.need(-int(v.replace(' ','')) in (r,s))
    for v,t in re.findall(r'\bx ([+-] \d+) = (-?\d+)',x.a):
        x.need(int(t)-int(v.replace(' ','')) in (r,s))
    for v,w,z,t in re.findall(r'(\d+)² ([+-] \d+) × (\d+) = (-?\d+)',x.a):
        x.need(int(v)==int(z) and int(w.replace(' ',''))==b and int(v)**2+b*int(z)==int(t)==0)
    if 0 < abs(c) <= 1000000 and 'çarpan' in x.a:
        for i in range(1,math.isqrt(abs(c))+1):
            if abs(c)%i == 0:
                x.allowed.update([i,abs(c)//i,i+abs(c)//i])
    for i,j,t in re.findall(r'(\d+) (?:ile|ve) (\d+).{0,12}toplamı (\d+)',x.a):
        x.need(int(i)+int(j)==int(t) and int(i)*int(j)==abs(c))
    for match in re.finditer(r'\bx\s*=\s*(-?\d+)',x.a):
        if not x.a[:match.start()].rstrip().endswith(('+','-','×','÷')):
            x.need(int(match[1]) in (r,s),'Bildirilen kök başlangıç denklemini sağlamıyor.')
    if '√' in x.a:
        for v in re.findall(r'√(\d+)',x.a):
            x.need(int(v) in (delta,-c))
    signed = {int(v) for v in re.findall(r'(?<![\w])(-?\d+)',x.a)}
    factors = {(int(a.replace(' ','')),int(d.replace(' ','')))
               for a,d in re.findall(r'\(x ([+-] \d+)\)\s*\(x ([+-] \d+)\)',x.a)}
    valid = any(i+j==b and i*j==c for i,j in factors)
    x.need(valid if factors else {r,s} <= signed, 'Kökler veya çarpanlar doğrulanamadı.')
    x.need(x.topic('çarp|sıfır|kök|denklem|karesi|karekö|sağla'))
    if 'böldüm' in x.q and not c:
        x.need('sıfır' in x.a and x.topic('tanımsız|sıfırdan farklı|sıfır olamaz'))


def work(x, m, n):
    k = math.lcm(m,n)
    a,b = k//m,k//n
    daily = a+b
    days,rest = divmod(k,daily)
    duration = F(k,daily)
    rounded = F(math.floor(duration*100+F(1,2)),100)
    rem = F(rest,daily)
    x.expect({m,n,k,a,b,daily,days,rest,days*daily,duration,rem,rounded,
              F(1,m),F(1,n),F(1,duration),duration/m,duration/n,F(m+n,2)},
             f'{k} parça, günde {daily} parça. Süre {duration} gün. Kalan süre {rem} gün.')
    for person,days_alone in re.findall(r'(\w+) (?:bir işi tek başına|ise aynı işi) (\d+) günde',x.source):
        for amount in re.findall(rf'\b{re.escape(person)} (?:tek başına da )?günde (\d+)',x.a):
            x.need(int(amount)*int(days_alone)==k,'Kişinin günlük katkısı süreyle uyuşmuyor.')
    for amount in re.findall(r'kalan (\d+) (?:parça|bölüm)',x.a):
        x.need(int(amount)==rest)
    for amount in re.findall(r'(\d+/\d+) (?:gün|çalışma)',x.a):
        x.need(number(amount) in (duration,rem))
    if 'yuvarla' in x.q:
        digits = str(math.floor(duration*1000)).zfill(3)
        x.allowed.update(map(int,digits[-2:]))
        x.need(x.has(duration,rounded) and x.topic('basamak|yuvarla'))
        for digit in re.findall(r'basamağı (\d+)|bu yüzden (\d+)[’\x27]',x.a):
            x.need((digit[0] or digit[1])==digits[-2])
        for value in re.findall(r'gününün (\d+/\d+)',x.a):
            x.need(number(value)==rem)
    elif not rest and x.has(duration/m,duration/n):
        x.need(x.topic('pay|iş|gün') and duration/m+duration/n==1)
    else:
        x.need(x.topic('parça|bölüm|iş|gün') and (x.has(duration) or
               rest and x.has(rem,rest,daily) and (x.has(k) or anchors(k,x.a))))
    for amount in re.findall(rf'(?:toplam süre|işin tamamı) ({NUMBER}) gün',x.a):
        x.need(number(amount) in (duration,rounded),'Toplam süre ilk soruyla uyuşmuyor.')


def balls(x, red, blue, green):
    n = red+blue+green
    p,z = F(red,n), F(red-1,n-1)
    pairs = math.comb(n,2)
    x.expect({red,blue,green,n,n-1,red-1,n-red,1,2,n*(n-1),pairs,math.comb(red,2),
              p,z,p*z,p*p,F(red,n-1)}, f'İlk olasılık {p}, sonraki {z}, birlikte {p*z}.')
    x.need(x.topic('bilye|çekiliş|kırmızı'))
    for count,r in re.findall(r'kalan (\d+) bilyenin (\d+)[’\x27]\w+ kırmızı',x.a):
        x.need((int(count),int(r))==(n-1,red-1))
    if 'çift' in x.q:
        x.need(x.has(pairs,p*z) and 'çift' in x.a)
        for v in re.findall(r'sonraki için (\d+) seçenek',x.a):
            x.need(int(v)==n-1)
        for first,last in re.findall(r'(\d+)[’\x27]\w+ (\d+)[’\x27]\w+ kadar numara',x.a):
            x.need(int(last)-int(first)+1==n)
        labels = re.findall(r'(\d+) ve (\d+) numaralı',x.a)
        for i,j in labels:
            x.need(i!=j and 1<=int(i)<=n and 1<=int(j)<=n)
        for a,b,c,d in re.findall(r'\((\d+), (\d+)\) ve \((\d+), (\d+)\)',x.a):
            x.need(a==d and b==c and a!=b)
            if red==2 and len(labels)==1:
                x.need(set(labels[0])=={a,b})
    elif 'yer değiştir' in x.q:
        x.need(x.has(red,red-1,n,n-1,blue,green) and x.topic('aynı kal|değişme'))
        x.need(re.search(rf'{n}[’\x27]\w+ {n-1}\b',x.a) and re.search(rf'{red}[’\x27]\w+ {red-1}\b',x.a))
        orig = re.search(r'(\d+) mavi ve (\d+) yeşil',x.source)
        x.need(orig and re.search(rf'\b{orig[2]} mavi ve {orig[1]} yeşil',x.a))
        x.need(F(red,n-1) in x.nums and x.topic('başka bir renk|kırmızı olma'))
    else:
        x.need(x.has(z,p*z) and (x.has(p) or x.has(red,n)))
        if 'geri' in x.a and x.has(p*p):
            for top,bot in re.findall(r'(\d+)/(\d+)',x.a):
                x.need(F(int(top),int(bot)) in (p,z,p*z,p*p))


def discount(x, price, rate):
    pay = F(price*(100-rate),100)
    x.expect({price,rate,100,100-rate,pay,price-pay,10,F(price,10),F(rate,10),F(100-rate,10)},
             f'%{100-rate} ödenir, tutar {pay} TL.')
    x.need(x.has(price,pay,100-rate) and pay in x.equal and 'tl' in x.a)
    x.need(all(number(v)==pay for v in re.findall(rf'({NUMBER}) tl öde',x.a)))


def ages(x, k, n, total):
    y = F(total-2*n,k+1)
    z = k*y
    x.expect({k,n,2*n,total,total-2*n,k+1,y,z,y+n,z+n,z-y,F(z+n,y+n)},
             f'Bugün {y} ve {z}. {n} yıl sonra {y+n} + {z+n} = {total}.')
    x.need(x.has(y,z,y+n,z+n,total) and x.topic('yaş|yıl|pay'))
    old,young = re.findall(r"(\w+)'",x.source)[:2]
    for person,age in ((old,z),(young,y)):
        stated = re.findall(rf'\b{re.escape(person)} ({NUMBER})\b',x.a)
        x.need(all(number(v) in (age,age+n) for v in stated),'Yaş ve kişi eşleşmesi yanlış.')


def percent(x, before, after):
    diff = abs(after-before)
    fwd,rev = F(diff,before),F(diff,after)
    direction = 'azal' if before>after else 'art'
    x.expect({before,after,diff,fwd,rev,100*fwd,100*rev,100},
             f'İlk değişim %{100*fwd}, ters yönde %{100*rev}. Fark {diff}.')
    x.need(x.has(before,diff,100*fwd) and direction in x.a and 'başlangıç' in x.a)
    if x.has(after) and rev!=fwd and 100*rev in x.asked:
        x.need(x.has(100*rev,rev) and x.topic('ters|tekrar|geri'))
    rates = re.findall(rf'(azal\w*|artış\w*) %({NUMBER})',x.a)
    for term,value in rates:
        x.need(number(value)==100*(fwd if term.startswith(direction) else rev))


def sharing(x, total, weights):
    m = re.search(r'isimler ([\w ,]+?),? oran(?:ı| da| de)? (\d+(?::\d+){1,5})\b',x.q)
    x.need(m,'Yeni paylar ve adlar soru içinden eşleştirilemedi.')
    names = re.split(', | ve ',m[1])
    parts = list(map(int,m[2].split(':')))
    x.need(len(set(names))==len(names)==len(parts))
    unit = F(total,sum(parts))
    amounts = {name:w*unit for name,w in zip(names,parts)}
    x.expect({total,*weights,*parts,sum(parts),unit,*amounts.values()},
             ', '.join(f'{name} {pay} TL' for name,pay in amounts.items()))
    given = []
    for name,value in re.findall(rf'(\w+) ({NUMBER}) tl\b',x.a):
        if name=='pay':
            x.need(number(value)==unit,'Bir payın tutarı değişen oranla uyuşmuyor.')
        elif name=='toplam':
            x.need(number(value)==total,'Paylaştırılan toplam değişti.')
        else:
            given.append((name,value))
    x.need(len(given)==len(amounts) and all(amounts.get(n)==number(v) for n,v in given)
           and set(n for n,_ in given)==set(names),'Yeni kişi ve tutar eşleşmesi doğrulanamadı.')
    x.need(x.has(total) and sum(amounts.values())==total)


def basic(x, left, op, right, result):
    x.expect({left,right,result},f'{left} {op} {right} = {result}')
    normalize = str.maketrans('×÷−','*/-')
    formula = f'{left}{op}{right}='.translate(normalize)
    x.need(result in x.equal and formula in x.a.translate(normalize).replace(' ',''),
           'İşlem ve sonuç birlikte doğrulanamadı.')


RULES = {'Dört işlem':basic,'Kombinasyon ve permütasyon':counting,'İkinci derece denklem':roots,
         'Ortak iş':work,'Geri koymadan çekiliş':balls,'İndirim':discount,
         'Yaş oranı':ages,'Yüzde değişimi':percent,'Oranla paylaşım':sharing}


def check(source, solution, question, answer, previous):
    rule = RULES.get(solution.name)
    if not rule or not solution.inputs:
        return
    if (not isinstance(question,str) or not isinstance(answer,str) or len(question)>1024 or
            len(answer)>4096 or re.search(r'\d{13,}',question+answer)):
        return
    try:
        x = Evidence(source,question,answer)
        if CHANGE.search(x.q) and rule not in (sharing,balls):
            raise ValueError('Yeni koşullar başlangıç çözümünden ayrı doğrulanmalı.')
        rule(x,*solution.inputs)
        x.finish(previous)
    except (ValueError, ArithmeticError, IndexError) as e:
        why = str(e) if isinstance(e,ValueError) and str(e) else 'Açıklama güvenle doğrulanamadı.'
        return 'incele',why[:220]
    return 'gecti',x.key,dict(kanit=x.key,esitlik=len(x.equal))
