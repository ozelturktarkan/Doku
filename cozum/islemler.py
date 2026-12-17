"""Takvim, sayılar, örüntüler ve algoritma izleri için küçük referans çözümler."""
import math
import re

from hesap import GUN, TARIH, tarih
from . import asallik
from .ortak import Result, numbers, require


def series(seq):
    # Aday kurallar tüm verilen terimlerle uyuşmalı, devamları çelişmemeli.
    delta=[b-a for a,b in zip(seq,seq[1:])]
    second=[b-a for a,b in zip(delta,delta[1:])]
    last=seq[-1]
    options={}
    if len(set(second))==1:
        next_diff=delta[-1]+second[-1]
        options[last+next_diff,last+2*next_diff+second[-1]]=f'İkinci fark sabit ({second[-1]}).'
    if delta[2:]==delta[:-2]:
        options[last+delta[-2],last+sum(delta[-2:])]=f'Son iki fark {delta[-2]} ve {delta[-1]} sırayla yineleniyor.'
    if all(a+b==c for a,b,c in zip(seq,seq[1:],seq[2:])):
        options[seq[-2]+last,seq[-2]+2*last]='Her terim önceki iki terimin toplamı.'
    if delta[0] and delta[1]%delta[0]==0:
        k=delta[1]//delta[0]
        b=seq[1]-k*seq[0]
        if all(k*x+b==y for x,y in zip(seq,seq[1:])):
            x=k*last+b
            options[x,k*x+b]=f'Tüm geçişlerde sonraki değer {k} × önceki değer + ({b}).'
    require(len(options)==1)
    (x,y),method=options.popitem()
    return Result('Sayı örüntüsü',f'{x}, {y}',method+' Bu örüntüye göre sınandı.','series')


def clock(minutes):
    day,t=divmod(minutes,1440)
    return f'{t//60:02}:{t%60:02}'+{-1:' (önceki gün)',0:'',1:' (ertesi gün)'}[day]


def offset(zone):
    h,_,m=zone[1:].partition(':')
    require(int(h)<=14 and int(m or 0)<60)
    return (1 if zone.startswith('+') else -1)*(int(h)*60+int(m or 0))


def dates(q):
    m=re.fullmatch(TARIH+' tarihinden '+TARIH+r' tarihine kadar kaç gün vardır \(başlangıç günü hariç, bitiş günü dâhil\)\?',q)
    if m:
        start,end=tarih(*m.groups()[:3]),tarih(*m.groups()[3:])
        return Result('Takvim farkı',f'{(end-start).days} gün','Gerçek takvimde iki tarih çıkarıldı. Başlangıç sayılmadı.',
                      inputs=(start,end))
    m=re.fullmatch(r'Bugün günlerden (\w+)\. (\d+) gün (sonra hangi gün olur|önce hangi gündü)\?',q)
    if m:
        diff=int(m[2])*(1 if m[3].startswith('sonra') else -1)
        return Result('Haftanın günü',GUN[(GUN.index(m[1])+diff)%7],f'{m[1]} gününden {diff} günlük kayma, 7 gün üzerinden hesaplandı.',
                      inputs=(m[1],diff))
    m=re.fullmatch(r'Başlangıç saati (\d\d):(\d\d) olan bir işlem (\d+) saat (\d+) dakika sürüyor\. İşlem saat kaçta biter\?',q)
    if m:
        hour,minute,h,t=map(int,m.groups())
        require(hour<24 and minute<60)
        return Result('Bitiş saati',clock((hour+h)*60+minute+t),f'Başlangıca {60*h+t} dakika eklendi.','clock',
                      inputs=(hour,minute,h,t))
    zone=r'[\w ]+ \(UTC([+−-]\d{1,2}(?::\d\d)?)\) için saat '
    m=re.fullmatch(zone+r'(\d\d):(\d\d) iken '+zone+r'kaçtır\? Yaz saati uygulamasını dikkate alma\.',q)
    if m:
        delta=offset(m[4])-offset(m[1])
        require(int(m[2])<24 and int(m[3])<60)
        return Result('Saat dilimi',clock(int(m[2])*60+int(m[3])+delta),
                      f'Sorudaki sabit UTC farklarına göre {delta} dakika kaydırıldı.','clock',
                      inputs=(offset(m[1]),int(m[2]),int(m[3]),offset(m[4])))


def integer(q):
    proof=re.fullmatch(r'([0-9]+) sayısının asal olduğunu bölenlerini kontrol ederek göster\.?',q)
    if proof:
        return asallik.solve(int(proof[1]))
    m=re.fullmatch(r'(\d+) (asal sayı mıdır\? Gerekçesiyle açıkla\.|sayısını asal çarpanlarına ayır ve kaç pozitif böleni olduğunu bul\.)',q)
    if m:
        n=int(m[1])
        require(1<n<=10**8)
        left=n
        primes={}
        p=2
        while p*p<=left:
            while left%p==0:
                left//=p
                primes[p]=primes.get(p,0)+1
            p+=1
        if left>1:
            primes[left]=1
        if m[2].startswith('asal'):
            answer=f'Evet, {n} asaldır.' if n in primes else f'Hayır, {n} asal değildir.'
            return Result('Asallık',answer,f'İlk asal bölen {min(primes)}.')
        superscript=str.maketrans('0123456789','⁰¹²³⁴⁵⁶⁷⁸⁹')
        factors=' × '.join(str(p)+(str(k).translate(superscript) if k>1 else '') for p,k in primes.items())
        count=math.prod(k+1 for k in primes.values())
        return Result('Asal çarpanlar ve bölenler',f'{n} = {factors}; {count} pozitif böleni vardır.',
                      'Asal üslerin birer fazlası çarpıldı.','factors')
    m=re.fullmatch(r'Onluk tabandaki (\d+) sayısını (ikilik tabana çevir|onaltılık tabanda yaz)\.',q)
    if m:
        n=int(m[1])
        if m[2].startswith('ikilik'):
            return Result('Onluktan ikiliğe',f'{n} = {n:b}₂','2 tabanındaki basamaklar hesaplandı.')
        return Result('Onluktan onaltılığa',f'{n} = 0x{n:X}','16 tabanındaki basamaklar hesaplandı.','hex')
    m=re.fullmatch(r'İkilik tabandaki ([01]+) sayısını onluk tabana çevir\.',q)
    if m:
        return Result('İkilikten onluğa',f'{m[1]}₂ = {int(m[1],2)}','Basamaklar 2 kuvvetleriyle toplandı.')
    m=re.fullmatch(r'(\d+) AND (\d+), \1 OR \2 ve \1 XOR \2 bit düzeyindeki işlemlerini hesapla\. İkilik gösterimi de yaz\.',q)
    if m:
        x,y=map(int,m.groups())
        ops=(x&y,x|y,x^y)
        return Result('Bit işlemleri',f'AND = {ops[0]}, OR = {ops[1]}, XOR = {ops[2]}',
                      'İkilik gösterimler ve üç işlemin sonuçları sınandı.','bits',(x,y,*ops),
                      inputs=tuple(sorted((x,y))))


def algorithm(q):
    m=re.fullmatch(r'Boş bir (yığın \(son giren ilk çıkar\)|kuyruk \(ilk giren ilk çıkar\)) üzerinde şu işlemler '
                   r'sırayla uygulanıyor: (.+)\. Hangi değerler hangi sırayla çıkarılır ve sonunda yapıda ne kalır\?',q)
    if m:
        stack=m[1].startswith('yığın')
        put,take=('push','pop') if stack else ('enqueue','dequeue')
        data,removed=[],[]
        for op in m[2].split(', '):
            insert=re.fullmatch(put+r'\((-?\d+)\)',op)
            if insert:
                data.append(int(insert[1]))
            else:
                require(op==take+'()' and data)
                removed.append(data.pop(-1 if stack else 0))
        return Result('Yığın' if stack else 'Kuyruk',f'çıkarılan değerler sırasıyla: {removed}; son içerik: {data}.',
                      'İşlemler sırayla uygulandı. '+('Son gelen önce çıktı.' if stack else 'İlk gelen önce çıktı.'),'storage')
    m=re.fullmatch(r'\[([0-9, -]+)\] listesini kabarcık sıralaması \(bubble sort\) ile küçükten büyüğe sırala\. Her geçişten sonra listeyi göster\.',q)
    if m:
        xs=numbers(m[1])
        steps=[]
        for end in range(len(xs)-1,0,-1):
            swaps=0
            for i in range(end):
                if xs[i]>xs[i+1]:
                    xs[i],xs[i+1]=xs[i+1],xs[i]
                    swaps+=1
            steps.append((len(steps)+1,str(xs),swaps))
            if swaps==0:
                break
        return Result('Kabarcık sıralaması',str(xs),f'{len(steps)} geçişin listeleri ve takas sayıları sınandı.','bubble',tuple(steps))
    m=re.fullmatch(r"\[([0-9, -]+)\] sıralı listesinde (-?\d+) değerini ikili arama ile ara ve adımları göster "
                   r"\(indisler 0'dan başlar, mid = \(lo \+ hi\) // 2\)\.",q)
    if m:
        xs,target=numbers(m[1]),int(m[2])
        require(xs==sorted(xs))
        lo,hi=0,len(xs)-1
        steps=[]
        answer=f'{target} listede yoktur.'
        while lo<=hi:
            mid=(lo+hi)//2
            steps.append((lo,hi,mid,mid,xs[mid]))
            if xs[mid]==target:
                answer=f'{target}, {mid} indisinde bulunur; {len(steps)} karşılaştırma yapılmıştır.'
                break
            if xs[mid]<target:
                lo=mid+1
            else:
                hi=mid-1
        return Result('İkili arama',answer,f'{len(steps)} karşılaştırmanın sınırları, orta indisleri ve değerleri sınandı.','binary',tuple(steps))


def solve(q):
    if q.startswith('Bu dizide sıradaki iki sayı nedir? '):
        m=re.fullmatch(r'Bu dizide sıradaki iki sayı nedir\? ([-\d, ]+), \.\.\.',q)
        require(m)
        seq=numbers(m[1])
        require(len(seq)>=6)
        return series(seq)
    if q.startswith(('Boş bir ','[')):
        return algorithm(q)
    if q.startswith('A = {'):
        m=re.fullmatch(r'A = \{([\d, -]+)\} ve B = \{([\d, -]+)\} olsun\. A ∪ B, A ∩ B, A \\ B, B \\ A kümelerini ve A △ B simetrik farkını bul\.',q)
        if m:
            a,b=map(lambda t:set(numbers(t)),m.groups())
            def show(xs):
                return '{'+', '.join(map(str,sorted(xs)))+'}' if xs else '∅'
            values=tuple(show(xs) for xs in (a|b,a&b,a-b,b-a,a^b))
            return Result('Küme işlemleri',' · '.join(values),'Birleşim, kesişim, iki yönlü fark ve simetrik fark hesaplandı.','sets',values)
    if 'Sezar şifresi' in q:
        encode=re.fullmatch(r'([A-Z]+) kelimesini, her harfi İngiliz alfabesinde (\d+) harf ileri kaydıran Sezar şifresiyle şifrele\.',q)
        m=encode or re.fullmatch(r'([A-Z]+) mesajı, (\d+) harf ileri kaydırmalı Sezar şifresiyle üretilmiştir\. Mesajı çöz\.',q)
        if m:
            shift=int(m[2])*(1 if encode else -1)
            text=''.join(chr(65+(ord(ch)-65+shift)%26) for ch in m[1])
            return Result('Sezar şifresi',text,f'26 harfli alfabede kaydırma {shift}.','word')
    return dates(q) or integer(q)
