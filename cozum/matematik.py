"""Sınırlı Türkçe matematik kalıpları. Parasal ve kesirli işlemlerde tam sayı veya kesir kullan."""
from fractions import Fraction as F
import math
import re

from .ortak import Result, numbers, require


def algebra(q):
    eq = r'(-?\d+)x ([+-]) (\d+)y = (-?\d+)'
    m = re.fullmatch('Aşağıdaki denklem sistemini çöz:\n'+eq+'\n'+eq, q)
    if m:
        a,b,c,d,e,f = map(int,(m[1],m[2]+m[3],m[4],m[5],m[6]+m[7],m[8]))
        det = a*e-b*d
        x,y = F(c*e-b*f,det), F(a*f-c*d,det)
        return Result('Denklem sistemi',f'x = {x}, y = {y}',f'İki denklemin determinantı {det}. İki bilinmeyen birlikte çözüldü.',
                      inputs=tuple(sorted(((a,b,c),(d,e,f)))))
    m = re.fullmatch(r"(?:x'i bul: )?(-?\d+)x ([+-]) (\d+) = (-?\d+)"
                     r"(?: denklemini çöz\.| ise x kaçtır\?|\. Çözümü adım adım yaz\.)",q)
    if m:
        a,b,c = int(m[1]),int(m[2]+m[3]),int(m[4])
        return Result('Doğrusal denklem',f'x = {F(c-b,a)}',f'Sabit terim çıkarılınca {a}x = {c-b}.',
                      inputs=(a,b,c))
    m = re.fullmatch(r'(?:Şu ikinci dereceden denklemi çöz: )?x²(?: ([+-]) (\d*)x)?(?: ([+-]) (\d+))? = 0'
                     r'(?: denkleminin köklerini bul\.)?',q)
    if m:
        b = int(m[1]+(m[2] or '1')) if m[1] else 0
        c = int(m[3]+m[4]) if m[3] else 0
        delta = b*b-4*c
        root = math.isqrt(delta)
        require(root*root==delta)
        x,y = F(-b-root,2),F(-b+root,2)
        answer = f'x = {x}, x = {y}' if root else f'x = {x} (çift katlı kök)'
        return Result('İkinci derece denklem',answer,f'Diskriminant {delta}. Kökler (−b ± √Δ) / 2 ile hesaplandı.','roots',
                      inputs=(1,b,c))
    m = re.fullmatch(r"(\w+)'\w+ yaşı, (\w+)'\w+ yaşının (\d+) katıdır\. (\d+) yıl sonra yaşları toplamı "
                     r"(\d+) olacaktır\. İkisinin bugünkü yaşları kaçtır\?",q)
    if m:
        k,t,total = map(int,m.groups()[2:])
        young = F(total-2*t,k+1)
        require(young>=0 and m[1]!=m[2])
        return Result('Yaş oranı',f'{m[2]} {young}, {m[1]} {k*young} yaşındadır.',
                      f'Bugünkü yaşlar toplamı {total-2*t}, oran {k} kat.',inputs=(k,t,total))


def counting(q):
    m = re.fullmatch(r'Bir torbada (\d+) kırmızı, (\d+) mavi ve (\d+) yeşil bilye var\. '
                     r'\(a\) Rastgele çekilen bir bilyenin kırmızı olma olasılığı nedir\? '
                     r'\(b\) Geri koymadan art arda çekilen iki bilyenin ikisinin de kırmızı olma olasılığı nedir\?',q)
    if m:
        red,blue,green = map(int,m.groups())
        n = red+blue+green
        require(n>=2)
        p = F(red,n)
        return Result('Geri koymadan çekiliş',f'(a) {p}  (b) {p*F(red-1,n-1)}',
                      f'Toplam {n} bilye. İkinci çekilişte kırmızı ve toplam sayıları birer azalır.',
                      inputs=(red,*sorted((blue,green))))
    patterns = (
        r'(\d+) kişilik bir gruptan \(a\) (\d+) kişilik bir komite kaç farklı şekilde seçilebilir\? '
        r'\(b\) Aynı gruptan \2 kişi, sıralamanın önemli olduğu \2 farklı göreve kaç farklı şekilde atanabilir\?',
        r'(\d+) sporcunun katıldığı bir yarışta \(a\) finale kalacak (\d+) sporcu kaç farklı şekilde belirlenebilir\? '
        r'\(b\) İlk \2 sıra \(derece sırası önemli\) kaç farklı şekilde oluşabilir\?',
        r'Bir menüde (\d+) farklı yemek var\. \(a\) (\d+) farklı yemek kaç farklı şekilde seçilebilir\? '
        r'\(b\) Seçilen \2 yemeğin servis sırası da önemliyse kaç farklı seçenek vardır\?',
        r'Bir rafta (\d+) farklı kitap var\. \(a\) Tatile götürmek için (\d+) kitap kaç farklı şekilde seçilebilir\? '
        r'\(b\) Bu kitaplardan \2 tanesi başka bir rafa yan yana kaç farklı sırada dizilebilir\?')
    for pattern in patterns:
        if m := re.fullmatch(pattern,q):
            n,k = map(int,m.groups())
            require(k<=n<=100)
            return Result('Kombinasyon ve permütasyon',f'(a) {math.comb(n,k)}  (b) {math.perm(n,k)}',
                          f'Sırasız seçim C({n},{k}), sıralı seçim P({n},{k}).',inputs=(n,k))
    m = re.fullmatch(r"(\d+) ve (\d+) sayılarının EBOB'unu ve EKOK'unu bul\.",q)
    if m:
        a,b = map(int,m.groups())
        return Result('EBOB ve EKOK',f'EBOB = {math.gcd(a,b)}, EKOK = {math.lcm(a,b)}',
                      'Ortak bölen ve ortak kat ayrı hesaplandı.',inputs=tuple(sorted((a,b))))
    m = re.fullmatch(r'Şu veri kümesinin aritmetik ortalamasını, ortancasını \(medyan\) ve açıklığını bul: ([-\d, ]+)',q)
    if m:
        values=sorted(numbers(m[1]))
        n=len(values)
        mean=F(sum(values),n)
        median=F(values[(n-1)//2]+values[n//2],2)
        return Result('Ortalama, medyan ve açıklık',f'Ortalama {mean}, ortanca {median}, açıklık {values[-1]-values[0]}.',
                      f'{n} değer sıralandı. Toplam {sum(values)}, uç değerler {values[0]} ve {values[-1]}.',
                      inputs=tuple(values))


def money(q):
    discounts = (r"(\d+) TL'lik bir üründe %(\d+) indirim uygulanırsa ödenecek tutar ne olur\? Adım adım göster\.",
                 r"Fiyatı (\d+) TL olan bir [\w ]+ %(\d+) indirimle satılıyor\. İndirimli fiyat kaç TL'dir\?",
                 r"Bir mağaza, etiket fiyatı (\d+) TL olan [\w ]+ için %(\d+) indirim yapıyor\. Müşteri kasada ne kadar öder\?")
    for pattern in discounts:
        if m:=re.fullmatch(pattern,q):
            price,off=map(int,m.groups())
            require(off<=100)
            return Result('İndirim',f"İndirimli fiyat {F(price*(100-off),100)} TL'dir.",
                          f'{price} TL üzerinden %{off} düşüldü.',inputs=(price,off))
    m=re.fullmatch(r'Bir [a-zçğıöşü ]+ (\d+) iken (\d+) oldu\. Yüzde kaç (arttı|azaldı)\?',q)
    if m:
        x,y=int(m[1]),int(m[2])
        require((x<y)==(m[3]=='arttı') and x!=y)
        direction='artış' if x<y else 'azalış'
        return Result('Yüzde değişimi',f'%{F(100*abs(y-x),x)} {direction} olmuştur.',
                      f'Fark {abs(y-x)}, başlangıç değeri {x}.',inputs=(x,y))
    m=re.fullmatch(r'(\d+) TL, yıllık %(\d+) basit faizle (\d+) yıl bankada kalıyor\. Kazanılan faiz ve dönem sonundaki toplam tutar nedir\?',q)
    if m:
        p,r,t=map(int,m.groups())
        interest=F(p*r*t,100)
        return Result('Basit faiz',f'Faiz {interest} TL, toplam tutar {p+interest} TL.',
                      f'{p} × {r}/100 × {t} ile faiz hesaplandı.',inputs=(p,r,t))
    m=re.fullmatch(r'(\d+) TL yıllık %(\d+) bileşik faizle (\d+) yıl değerlendiriliyor \(faiz yılda bir kez ekleniyor\)\. '
                   r'\3\. yılın sonunda hesapta kaç TL olur\?',q)
    if m:
        p,r,t=map(int,m.groups())
        require(t<=30 and r<=1000)
        return Result('Yıllık bileşik faiz',f'{p*F(100+r,100)**t} TL',f'Anapara {t} kez {F(100+r,100)} ile çarpıldı.',
                      inputs=(p,r,t))
    m=re.fullmatch(r'(\d+) TL; ([\w, ]+) arasında (\d+(?::\d+){1,5}) oranında paylaştırılıyor\. Her biri kaç TL alır\?',q)
    if m:
        names=re.split(r', | ve ',m[2])
        parts=list(map(int,m[3].split(':')))
        require(len(set(names))==len(names)==len(parts))
        unit=F(int(m[1]),sum(parts))
        split=', '.join(f'{name} {unit*part} TL' for name,part in zip(names,parts))
        return Result('Oranla paylaşım',split+' alır.',f'{sum(parts)} payın her biri {unit} TL.',
                      inputs=(int(m[1]),tuple(sorted(parts))))


def solve(q):
    q=q.replace('−','-')
    for solver in (algebra,counting,money):
        result=solver(q)
        if result:
            return result
    m=re.fullmatch(r"(?:Şu işlemi yap ve sonucu sadeleştir: )?(-?\d+/\d+) ([-+]) (-?\d+/\d+)"
                   r"(?: işleminin sonucu nedir\? En sade hâliyle yaz\.)?",q)
    if m:
        a,b=F(m[1]),F(m[3])
        return Result('Kesir işlemi',str(a+b if m[2]=='+' else a-b),
                      f'Ortak payda {math.lcm(a.denominator,b.denominator)} üzerinden sadeleştirildi.','reduced',
                      inputs=(m[2],*sorted((m[1],m[3]))) if m[2]=='+' else (m[2],m[1],m[3]))
    m=re.fullmatch(r"Bir dikdörtgenin uzun kenarı kısa kenarından (\d+) m fazladır ve çevresi (\d+) m'dir\. "
                   r"Kenar uzunluklarını ve alanını bul\.",q)
    if m:
        diff,perim=map(int,m.groups())
        x=F(perim-2*diff,4)
        require(x>0)
        return Result('Dikdörtgen',f'Kenarlar {x} m ve {x+diff} m, alan {x*(x+diff)} m².',
                      f'Çevrenin yarısı {F(perim,2)} m, kenar farkı {diff} m.',inputs=(diff,perim))
    m=re.fullmatch(r'Dik kenarları (\d+) cm ve (\d+) cm olan bir dik üçgenin hipotenüsünü, çevresini ve alanını bul\.',q)
    if m:
        x,y=map(int,m.groups())
        h=math.isqrt(x*x+y*y)
        require(h*h==x*x+y*y and x*y>0)
        return Result('Dik üçgen',f'Hipotenüs {h} cm, çevre {x+y+h} cm, alan {F(x*y,2)} cm².',
                      f'Pisagor bağıntısı ile {x}² + {y}² = {h}².',inputs=tuple(sorted((x,y))))
    m=re.fullmatch(r'(-?\d+, -?\d+, -?\d+, -?\d+), \.\.\. aritmetik dizisinin (\d+)\. terimini ve ilk \2 teriminin toplamını bul\.',q)
    if m:
        xs=numbers(m[1])
        n=int(m[2])
        delta=xs[1]-xs[0]
        require(n>0 and all(x==xs[0]+i*delta for i,x in enumerate(xs)))
        last=xs[0]+(n-1)*delta
        return Result('Aritmetik dizi',f'{n}. terim {last}, ilk {n} terimin toplamı {F(n*(xs[0]+last),2)}.',
                      f'Ortak fark {delta}. Toplam ilk ve son terimin ortalamasının {n} katı.',
                      inputs=(tuple(xs),n))
    m=re.fullmatch(r"(\d+(?:[.,]\d+)?) litre su, (\d+) ml'lik bardaklarla kaç bardak eder\?",q)
    if m:
        volume=1000*F(m[1].replace(',','.'))
        return Result('Hacim',f'{volume/int(m[2])} bardak',f'{m[1]} litre {volume} ml eder.',
                      inputs=(volume,int(m[2])))
    m=re.fullmatch(r'(\d+) dakika kaç saat kaç dakikadır\?',q)
    if m:
        h,minute=divmod(int(m[1]),60)
        return Result('Süre',f'{h} saat {minute} dakika','60 ile bölüm ve kalan hesaplandı.',inputs=(int(m[1]),))
    m=re.fullmatch(r'Saatte (\d+) km hız, saniyede kaç metreye eşittir\?',q)
    if m:
        return Result('Hız birimi',f'{F(5*int(m[1]),18)} m/s','Kilometre/saat değeri 5/18 ile çarpıldı.',
                      inputs=(int(m[1]),))
    m=re.fullmatch(r'(\w+) bir işi tek başına (\d+) günde, (\w+) ise aynı işi (\d+) günde bitiriyor\. İkisi birlikte çalışırsa iş kaç günde biter\?',q)
    if m:
        x,y=int(m[2]),int(m[4])
        distinct=m[1]!=m[3] and m[1].isalpha() and m[3].isalpha()
        return Result('Ortak iş',f'Birlikte {1/(F(1,x)+F(1,y))} günde bitirirler.',
                      f'Günlük iş miktarları 1/{x} ve 1/{y} toplandı.',
                      inputs=tuple(sorted((x,y))) if distinct else ())
    m=re.fullmatch(r"Bir araç önce (\d+) saat boyunca saatte (\d+) km hızla, ardından (\d+) saat boyunca saatte (\d+) km hızla gidiyor\. "
                   r"Toplam kaç km yol almıştır ve ortalama hızı kaç km/sa'dir\?",q)
    if m:
        t,u,s,v=map(int,m.groups())
        distance=t*u+s*v
        return Result('Yol ve hız',f'Toplam {distance} km; ortalama hız {F(distance,t+s)} km/sa.',
                      f'{distance} km, toplam {t+s} saate bölündü.',inputs=tuple(sorted(((t,u),(s,v)))))
