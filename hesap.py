"""Tanıdık soru kalıpları için bağımsız, sınırlı referans hesapları."""
import datetime as dt
from fractions import Fraction
import math
import operator
import re

import kalite
import odeme

AY = 'Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık'.split()
GUN = 'Pazartesi Salı Çarşamba Perşembe Cuma Cumartesi Pazar'.split()
TARIH = r'(\d{1,2}) (\w+) (\d{4})'
SAYI = r'(-?\d{1,12}(?:[.,/]\d{1,12})?)'
ISLEM = {'+':operator.add, '-':operator.sub, '−':operator.sub, '*':operator.mul, '×':operator.mul,
         '÷':operator.truediv, '/':operator.truediv}
BIRIM = [{'m':100,'cm':1,'km':100000}, {'s':1,'min':60,'h':3600}, {'g':1,'kg':1000},
         {'L':1000,'mL':1}, {'cm²':1,'m²':10000}]
ALFABE = 'abcçdefgğhıijklmnoöprsştuüvyz'


def sayı(s):
    return Fraction(s.replace(',', '.'))


def tarih(day, month, year):
    return dt.date(int(year), AY.index(month)+1, int(day))


def katsayı(x):
    return int(x+'1') if x in ('','-','+') else int(x)


def beklenen(q):
    m = re.fullmatch(r'(-?\d{1,12})\s*([+*×÷/−-])\s*(-?\d{1,12})\s*(?:kaç(?:tır| eder)?|=)?\s*\??', q, re.I)
    if m:
        return 'Dört işlem', ISLEM[m[2]](sayı(m[1]), sayı(m[3]))
    m = re.fullmatch(r'Tam olarak hesaplayın; sonuç tam sayı değilse en sade kesir olarak verin: '
                     rf'\({SAYI} ([+-]) {SAYI}\) ([×÷]) {SAYI} ([×÷]) {SAYI}', q)
    if m:
        result = ISLEM[m[2]](sayı(m[1]), sayı(m[3]))
        for i in (4, 6):
            result = ISLEM[m[i]](result, sayı(m[i+1]))
        return 'Kesirli işlem', result
    m = re.fullmatch(r"(\d{1,12}) ve (\d{1,12}) sayılarının EBOB ve EKOK'unu bulun\.",q)
    if m:
        a,b = map(int,m.groups())
        return 'EBOB ve EKOK', (math.gcd(a,b), math.lcm(a,b))
    m = re.fullmatch(r'([1-9]\d{0,7}) sayısını asal çarpanlarına ayırın\.',q)
    if m and int(m[1])>1:
        n, factors, p = int(m[1]), [], 2
        while p*p <= n:
            power = 0
            while n%p == 0:
                n //= p
                power += 1
            if power:
                factors.append(str(p)+(f'^{power}' if power>1 else ''))
            p += 1
        if n>1:
            factors.append(str(n))
        return 'Asal çarpanlar', m[1]+' = '+' × '.join(factors)
    m = re.fullmatch(SAYI+r' (\w+) kaç (\w+) eder\?',q)
    if m:
        for units in BIRIM:
            if m[2] in units and m[3] in units:
                return 'Birim dönüşümü', (sayı(m[1])*units[m[2]]/units[m[3]], m[3])
    m = re.fullmatch(TARIH+' ile '+TARIH+r' arasında kaç gün vardır \(başlangıç günü sayılmaz, bitiş günü sayılır\)\?', q)
    if m:
        return 'Gün farkı', (tarih(*m.groups()[3:])-tarih(*m.groups()[:3])).days
    m = re.fullmatch(TARIH+r' bir (\w+) günüdür\. (\d{1,6}) gün sonra haftanın hangi günüdür ve tarih nedir\?', q)
    if m:
        start = tarih(*m.groups()[:3])
        if GUN[start.weekday()] != m[4]:
            raise ValueError('Başlangıç günü hatalı.')
        end = start+dt.timedelta(days=int(m[5]))
        return 'Takvim', f'{GUN[end.weekday()]}, {end.day} {AY[end.month-1]} {end.year}'
    m = re.fullmatch(r'''"(\w+)" kelimesinde '(.)' harfi kaç kez geçer\?''', q)
    if m:
        return 'Harf sayısı', m[1].count(m[2])
    m = re.fullmatch(r'"(.+)" ifadesinde kaç kelime ve boşluklar hariç kaç karakter vardır\?',q)
    if m:
        return 'Kelime ve karakter', (len(m[1].split()),len(''.join(m[1].split())))
    prefix = 'Kelimelerin sırasını tersine çevirin (harfleri değil): '
    if q.startswith(prefix):
        return 'Ters sıra', ' '.join(q[len(prefix):].split()[::-1])
    prefix = 'Bu kelimeleri Türk alfabesine göre sıralayın: '
    if q.startswith(prefix):
        def key(word):
            return [ALFABE.index(c) for c in word.replace('I','ı').replace('İ','i').lower()]
        return 'Türkçe sıralama', ', '.join(sorted(q[len(prefix):].split(', '), key=key))
    m = re.fullmatch(r"x'i bulun: (-?\d{0,8})x ([+-]) (\d{1,8}) = (-?\d{0,8})x ([+-]) (\d{1,8})",q)
    if m:
        return 'Denklem', f'x = {Fraction(int(m[5]+m[6])-int(m[2]+m[3]),katsayı(m[1])-katsayı(m[4]))}'
    eq = r'(-?\d{0,8})x ([+-]) (\d{0,8})y = (-?\d{1,8})'
    m = re.fullmatch('Denklem sistemini çözün:\n'+eq+'\n'+eq, q)
    if m:
        a,b,c,d,e,f = map(katsayı,(m[1],m[2]+m[3],m[4],m[5],m[6]+m[7],m[8]))
        det = a*e-b*d
        return 'Denklem sistemi', f'x = {Fraction(c*e-b*f,det)}, y = {Fraction(a*f-c*d,det)}'
    m = re.fullmatch(rf"\w+ önce {SAYI} km yolu {SAYI} km/sa hızla, ardından {SAYI} km yolu "
                     rf"{SAYI} km/sa hızla gidiyor\. Tüm yolculuğun ortalama hızı kaç km/sa'dir\?",q)
    if m:
        x,v,y,w = map(sayı,m.groups())
        return 'Ortalama hız', (x+y)/(x/v+y/w)
    m = re.fullmatch(rf'Bir ceketin fiyatı {SAYI} TL\. Ceket %{SAYI} indirimli satılıyor ve indirimli fiyata %{SAYI} KDV ekleniyor\. Son fiyat nedir\?',q)
    if m:
        price,off,tax = map(sayı,m.groups())
        return 'İndirim ve KDV', price*(100-off)*(100+tax)/10000
    m = re.fullmatch(rf'\w+, tanesi {SAYI} TL olan {SAYI} \w+ ve tanesi {SAYI} TL olan {SAYI} \w+ alıyor\. \w+ ödemeyi {SAYI} TL ile yapıyor\. \w+ ne kadar para üstü alır\?',q)
    if m:
        a,b,c,d,pay = map(sayı,m.groups())
        return 'Para üstü', pay-a*b-c*d
    m = re.fullmatch(rf"\w+'\w+ {SAYI} TL birikimi var ve her hafta {SAYI} TL ekliyor\. Kaç tam hafta sonra \w+'\w+ en az {SAYI} TL parası olur\?",q)
    if m:
        start,week,goal = map(sayı,m.groups())
        return 'Birikim', math.ceil((goal-start)/week)
    m = re.fullmatch(rf'Bir ebeveyn {SAYI} yaşında\. {SAYI} yıl sonra ebeveynin yaşı, çocuğunun o zamanki yaşının {SAYI} katı olacak\. Çocuk şimdi kaç yaşında\?',q)
    if m:
        age,years,ratio = map(sayı,m.groups())
        return 'Yaş', (age+years)/ratio-years
    m = re.fullmatch(rf'{SAYI} kişilik bir tarifte {SAYI} g un ve {SAYI} g şeker kullanılıyor\. {SAYI} kişi için kaç gram un ve şeker gerekir\?',q)
    if m:
        n,a,b,k = map(sayı,m.groups())
        return 'Tarif ölçekleme', (a*k/n,b*k/n)
    m = re.fullmatch(rf'Yıllık %{SAYI} bileşik faiz veren bir hesaba {SAYI} TL yatırıyorsunuz\. (\d{{1,2}}) yıl sonra hesapta ne kadar para olur\? Kuruşa yuvarlayın\.',q)
    if m:
        amount = sayı(m[2])*(1+sayı(m[1])/100)**int(m[3])
        return 'Bileşik faiz', amount
    m = re.fullmatch(rf'Bir musluk bir depoyu {SAYI} saatte, başka bir musluk aynı depoyu {SAYI} saatte dolduruyor\. İki musluk birlikte açılırsa depo kaç dakikada dolar\?',q)
    if m:
        a,b = map(sayı,m.groups())
        return 'Musluk', 60*a*b/(a+b)


def yarış(q, answer):
    header, *lines = q.splitlines()
    m = re.fullmatch(r'(\d) koşucu — (.+) — bir yarışı beraberlik olmadan bitirdi\. İpuçları:', header)
    if not m or not lines or not lines[-1].startswith('Bitiş sırası nedir'):
        return None
    order = answer.split(' > ')
    if sorted(order) != sorted(m[2].split(', ')) or len(order) != int(m[1]):
        return 'incele','Yanıttaki sıralamayı koşucu listesiyle eşleştiremedim.'
    pos = {name:i for i,name in enumerate(order,1)}
    for clue in lines[:-1]:
        if t := re.fullmatch(r'- (\w+) (\d)\. sırada bitirdi\.',clue):
            valid = pos[t[1]] == int(t[2])
        elif t := re.fullmatch(r'- (\w+) (birinci|sonuncu) olmadı\.',clue):
            valid = pos[t[1]] != (1 if t[2]=='birinci' else len(pos))
        elif t := re.fullmatch(r"- (\w+), (\w+)'\w+ (hemen )?önce bitirdi\.",clue):
            delta = pos[t[2]]-pos[t[1]]
            valid = delta == 1 if t[3] else delta > 0
        else:
            return None
        if not valid:
            return 'ayir', 'Sıralama şu ipucuyla çelişiyor · '+clue[2:]
    if len(lines)>1:
        return 'gecti',f'Sıralama {len(lines)-1} ipucuyla uyumlu.'


def check(q, a):
    if not isinstance(q,str) or not q.strip() or len(q)>4096 or not isinstance(a,(str,int,float)) or isinstance(a,bool):
        return None
    q, a = q.strip(), str(a).strip()
    answer = a.rsplit('**Cevap:**',1)[-1].strip()
    problem = kalite.check_math(dict(soru=q,yanıt=a))
    if problem:
        return 'ayir', problem[1]
    try:
        if 'para üstü' in q:
            order=odeme.purchase(q)
            if order:
                return odeme.check(order,a)
        if 'koşucu —' in q:
            return yarış(q,answer)
        ref = beklenen(q)
        if not ref:
            return None
        label, expected = ref
        if isinstance(expected, str):
            if expected != answer:
                return 'incele',f'{label} için beklenen yazım “{expected[:160]}”, bulunan “{answer[:160]}”.'
        else:
            if label == 'Birim dönüşümü':
                expected, unit = expected
                if not answer.endswith(' '+unit):
                    return 'incele',f'Hedef birim {unit} doğrulanamadı.'
                answer = answer[:-len(unit)].strip()
            if isinstance(expected, tuple):
                given = tuple(sayı(s) for s in answer.split(', ')) if len(answer)<120 else ()
                expected = tuple(map(Fraction,expected))
            elif re.fullmatch(r'-?\d{1,40}([.,/]\d{1,40})?\.?',answer):
                given = sayı(answer.removesuffix('.'))
            else:
                return 'incele',f'{label} için beklenen sonuç {expected}. Nihai sayı ayrı okunamadı.'
            if label in ('Bileşik faiz','İndirim ve KDV'):
                rounded = {round(expected,2), Fraction(math.floor(expected*100+Fraction(1,2)),100)}
                if given in rounded or (given == expected and label == 'İndirim ve KDV'):
                    return 'gecti',f'{label} doğrulandı · {answer} TL'
                if abs(expected-given) == Fraction(1,200):
                    return 'incele',f'{label} · Sonuç {float(expected):.3f} TL, yanıt {answer} TL. Yarım kuruşun yuvarlama yönünü kontrol edin.'
                expected = round(expected,2)
            if given != expected:
                return 'ayir',f'{label} için beklenen sonuç {göster(expected)}, verilen {answer[:120]}.'
            if label == 'Kesirli işlem' and str(expected) != answer:
                return 'incele',f'Sonuç eşdeğer. İstenen sade kesir veya tam sayı {expected}.'
        return 'gecti',f'{label} doğrulandı · {göster(expected)[:160]}'
    except (ValueError, ArithmeticError, KeyError):
        return 'incele','Tanınan soru ya da yanıttaki değerler güvenle çözümlenemedi.'


def göster(value):
    return ', '.join(map(str,value)) if isinstance(value,tuple) else str(value)
