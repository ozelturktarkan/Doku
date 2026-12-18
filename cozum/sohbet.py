"""Yapısı tanınan çok turlu konuşmalarda hesapları kullanıcı verisinden sınar.

Bir kural yalnızca kendi bağlamında çalışır. Önerilen oran, hız veya süre
gibi serbest seçimler ayrıca işaretlenir. Belirsiz turda zincir durur.
"""
from decimal import Decimal as D, ROUND_HALF_UP
from math import ceil, isqrt, lcm
from fractions import Fraction
import re
from metin import lower
from .ortak import require

# Türkçe para ve ölçüler. Saat ve kesir için ayrı okuyucu kullanılır.
NUMBER = re.compile(r'[0-9]+(?:\.[0-9]{3})*(?:,[0-9]+)?')
NEGATIVE = re.compile(r'(?:^|[\s(])[−-]\d')
LIMIT = 4096


def clean(s):
    return ' '.join(lower(s).replace('’',"'").replace('**','').split())


def value(s):
    require(len(s)<=16 and NUMBER.fullmatch(s))
    return D(s.replace('.','').replace(',','.'))


def numbers(s):
    require(not re.search(r"\d+[,.]\d+[,.]\d+[,.]\d+",s) and not NEGATIVE.search(s) and not re.search(r'\d[eE][+\-]?\d',s))
    return [value(x) for x in NUMBER.findall(s)]


def integer(n):
    require(n==int(n) and 0<n<=10**9)
    return int(n)


def formatted(n):
    if isinstance(n,str):
        return n
    s=format(D(n),'f')
    return (s.rstrip('0').rstrip('.') if '.' in s else s).replace('.',',')


def terms(s,*patterns):
    for pattern in patterns:
        require(re.search(pattern,s))


def qnums(q,count,*constraints):
    terms(q,*constraints)
    parts=numbers(q)
    require(len(parts)==count and all(0<n<=10**9 for n in parts))
    return parts


def money(x):
    require(x==x.quantize(D('0.01')))
    return x


def amount(*values, units=(), operations='', labels=(), partial=False):
    """Her ara değeri ve işlemi sırayla karşılaştır. Yeni sayı varsa dur."""
    def check(a):
        raw=clean(a)
        require(not re.search(r'\b(?:yanlış|hatalı|değil|olmaz|küçük|eksik)\b',raw))
        nums=numbers(raw)
        require(nums==list(values))
        require(not re.search(r'\d\s*(?:dolar|euro|usd|metreküp|saniye|milimetre)\b',raw))
        require(''.join(re.findall(r'[÷×=≈+*/−]|(?<=\d)\s*-(?=\s*\d)',raw)).replace('-','−').replace(' ','')==operations)
        terms(raw,*labels)
        parts=list(NUMBER.finditer(raw))
        for i,unit in units:
            require(re.match(r'\s*(?:'+unit+r')',raw[parts[i].end():]))
            if unit in {'tl','kg','cm','ml','m²','km/sa','km'}:
                require(re.match(r'\s*'+unit+r'(?!\w)',raw[parts[i].end():]))
        return ' · '.join(formatted(x) for x in nums)
    return check,' · '.join(formatted(x) for x in values),partial


def rule(check,expected,partial=False):
    return check,expected,partial


def book(q,a):
    pages,days=map(integer,qnums(q[0],2,r'\d+ sayfalık',r'\d+ günde',r'günde kaç sayfa'))
    require(pages%days==0)
    yield amount(pages//days,days,pages,units=((0,'sayfa'),(1,'gün'),(2,'sayfa')))
    new,=qnums(q[1],1,r'\d+ sayfa')
    new=integer(new)
    require(new%days==0)
    yield amount(new,days,new//days,new//days,operations='÷=',units=((-1,'sayfa'),))
    period,off=map(integer,qnums(q[2],2,'hafta son','okuyam'))
    require(days==period and off<days)
    days-=off
    n,extra=divmod(new,days)
    require(extra>0 and n>0)
    yield amount(period,off,days,n,days*n,extra,extra,n+1,days-extra,n,extra,n+1,days-extra,n,new,
                 operations='−=×+×=',units=((2,'okuma gün'),(6,'gün'),(7,'sayfa'),(8,'gün'),(9,'sayfa'),(-1,'sayfa')))


def fruit(q,a):
    x,px,y,py=qnums(q[0],4,'kg elma','kg da muz','kilosu','toplam')
    cost=money(x*px)
    yield amount(x,px,cost,y,py,money(y*py),money(cost+y*py),operations='×=×=',
                 units=((2,'tl'),(5,'tl'),(6,'tl')),labels=('elma.*muz.*toplam',))
    old,qty=qnums(q[1],2,'muz','değil','kg')
    require(old==y)
    sub=money(qty*py)
    yield amount(cost,qty,py,sub,cost+sub,operations='×=',units=((0,'tl'),(3,'tl'),(4,'tl')),labels=('elma.*muz.*toplam',))
    old,price=qnums(q[2],2,'elma','kilo','değil')
    require(old==px)
    yield amount(x,price,money(x*price),qty,sub,x*price+sub,operations='×=',
                 units=((2,'tl'),(3,'kg'),(4,'tl'),(5,'tl')),labels=('elma.*muz.*toplam',))


def buses(q,a):
    children,teachers,seats=map(integer,qnums(q[0],3,r'\d+ öğrenci.*\d+ öğretmen',r'otobüs.*\d+ kişilik'))
    total=children+teachers
    count=(total+seats-1)//seats
    require(count>1)
    yield amount(children,teachers,total,seats,count,seats*count,seats*count-total,
                 units=((0,'öğrenci'),(1,'öğretmen'),(3,'kişilik'),(4,'otobüs'),(5,'koltu')),labels=('boş',))
    old,updated=map(integer,qnums(q[1],2,'öğrenci','değil'))
    require(old==children)
    total=updated+teachers
    require(total<=seats)
    yield amount(updated,teachers,total,1,seats,total,seats-total,operations='−=',
                 units=((0,'öğrenci'),(1,'öğretmen'),(3,'otobüs'),(-1,'boş')))
    extra,=qnums(q[2],1,'veli','gelecek')
    total+=integer(extra)
    require(total<=seats)
    yield amount(updated,teachers,extra,total,1,seats,total,seats-total,operations='++=−=',
                 units=((0,'öğrenci'),(1,'öğretmen'),(2,'veli'),(4,'otobüs'),(-1,'boş')))


def bike(q,a):
    daily,=qnums(q[0],1,'arkadaşımla','bisiklet',r'günde.*km')
    # Kullanıcının vermediği hız yalnızca örnek varsayımıdır.
    speed=value(re.search(r'ortalama ([0-9,]+) km/sa\b',a[0])[1])
    require(speed>0)
    yield amount(daily,speed,daily/speed,units=((0,'km'),(1,'km/sa'),(2,'saat')),operations='/',partial=True)
    distance,=qnums(q[1],1,'rota','km')
    days=integer(distance/daily)
    yield amount(distance,daily,days,days-1,operations='÷=',units=((2,'gün'),(3,'gece')))
    price,nights=qnums(q[2],2,'kişi başı','tl','gece','kamp')
    require(nights==days-1)
    rate=money(price*2)
    yield amount(rate,nights,nights*rate,units=((0,'tl'),(1,'gece'),(2,'tl')),labels=('iki kişi',))
    qnums(q[3],0,'bir gün','hiç yol alam')
    yield amount(daily,days,days+1,nights+1,2,price,(nights+1)*rate,rate,
                 operations='××=',units=((0,'km'),(2,'gün'),(3,'gece'),(4,'kişi'),(5,'tl'),(6,'tl'),(7,'tl')))


def tiles(q,a):
    w,h,area=qnums(q[0],3,r'\d+ × \d+ cm',r'zemin .*m²')
    unit=w*h/10000
    # Fire yüzdesi tavsiyedir. Sonraki turlarda aynı yüzdeyi koru.
    waste=value(re.search(r'%([0-9,]+) pay',a[0])[1])
    require(0<waste<100)
    factor=1+waste/100
    def approx(x):
        return x.quantize(D('0.01'),rounding=ROUND_HALF_UP)
    yield amount(w/100,h/100,unit,area,unit,approx(area/unit),ceil(area/unit),waste,area*factor,unit,
                 approx(area*factor/unit),ceil(area*factor/unit),operations='×=÷≈÷≈',
                 units=((2,'m²'),(6,'adet'),(-1,'adet')),partial=True)
    area,=qnums(q[1],1,'zemin','m²')
    qty=integer(area/unit)
    yield amount(w,h,area,unit,qty,waste,qty,factor,ceil(qty*factor),operations='×÷=×=',
                 units=((1,'cm'),(4,'adet'),(-1,'adet')),labels=(r'%\d+ pay',))
    w,h=qnums(q[2],2,'fayans',r'\d+ × \d+ cm')
    unit=w*h/10000
    qty=integer(area/unit)
    yield amount(w/100,h/100,unit,area,area,unit,qty,waste,ceil(qty*factor),
                 operations='×=÷=',units=((2,'m²'),(3,'m²'),(6,'adet'),(-1,'adet')),labels=(r'%\d+ pay',))


def bills(q,a):
    share,=qnums(q[0],1,'üç kişi',r'%\d+',r'eşit bölüş')
    require(share<100)
    main=re.search(r"(\w+)'[ıiuü]n odası",q[0])[1]
    second=re.search(r"(\w+)'l[ae] eşit",q[0])[1]
    other=(100-share)/2
    yield amount(share,other,other,100,labels=(main+r' %\d+.*'+second+r' %\d+.*sen.*%\d+.*%100',))
    bill,=qnums(q[1],1,'elektrik','tl')
    high=money(bill*share/100)
    low=money(bill*other/100)
    yield amount(share,high,other,low,other,low,units=((1,'tl'),(3,'tl'),(5,'tl')),
                 labels=(main+r' \(%.*'+second+r' \(%.*sen \(%',))
    net,=qnums(q[2],1,'internet','herkes eşit','tl')
    part=money(net/3)
    yield amount(net,3,part,operations='÷=',units=((-1,'tl'),),labels=('kişi başı','elektrik.*aynı',))
    qnums(q[3],0,main,'ben','toplam')
    yield amount(high+part,low+part,high,part,high+part,low,part,low+part,low,part,low+part,bill+net,
                 units=tuple((i,'tl') for i in range(12)),
                 labels=(main+r' \d+.*sen \d+.*elektrik.*internet.*toplam.*\| '+main+r' \|.*\| sen \|.*\| '+second+r' \|',))


def coffee(q,a):
    qnums(q[0],0,'french press','sert')
    ratio=value(re.search(r'1 ölçü kahveye ([0-9,]+) ölçü su',a[0])[1])
    require(ratio>1)
    yield amount(1,ratio,partial=True)
    water,=qnums(q[1],1,'ml su','kahve')
    def rnd(x,scale='1'):
        return x.quantize(D(scale),rounding=ROUND_HALF_UP)
    g=rnd(water/ratio)
    yield amount(water,water,water,ratio,rnd(water/ratio,'0.1'),g,operations='÷≈',
                 units=((0,'ml'),(1,'gram'),(-1,'gram kahve')))
    qnums(q[2],0,'demleme','süre')
    minutes=value(re.search(r'([0-9,]+) dakika',a[2])[1])
    require(minutes>0)
    yield amount(minutes,units=((0,'dakika'),),partial=True)
    qnums(q[3],0,'iki kişi','aynı miktar')
    yield amount(2*water,2*g,minutes,water,g,units=((0,'ml'),(1,'gram kahve'),(2,'dakika'),(3,'ml'),(4,'gram kahve')),
                 labels=('iki porsiyon','iki kez'))


def clocks(q,a):
    def clock(text):
        h,m=map(int,text.split('.'))
        require(h<24 and m<60)
        return h*60+m
    def time(t):
        require(0<=t<24*60)  # Gün değişimini ayrıca açıklamak gerekir.
        return f'{t//60:02d}.{t%60:02d}'
    def offsets(text):
        out=[int(n) for n in re.findall(r'utc([+-]\d{1,2})\b',text)]
        require(all(-12<=n<=14 for n in out))
        return out
    def read_time(text):
        t,=re.findall(r'\b\d\d?\.\d\d\b',text)
        return clock(t)
    def signature(*tokens,labels):
        def check(a):
            text=clean(a)
            terms(text,*labels)
            require(re.findall(r'\d+(?:\.\d+)?',text)==list(map(str,tokens)))
            require(not NEGATIVE.search(text) and 'ileride' not in text and 'değil' not in text)
            require('+' not in text and text.count('−')==(1 if len(tokens)>4 else 0))
            return ' · '.join(map(str,tokens))
        return rule(check,' · '.join(map(str,tokens)))
    date=re.match(r'(\d{1,2} \w+)',q[0])[1]
    dt=date.split()[0]
    src,=re.findall(r"(\w+) saatiyle",q[0])
    home,first=re.findall(r'(\w+) için utc',q[0])
    require(src==home and first!=home and len(re.findall(r'\d+',q[0]))==5)
    start=read_time(q[0])
    base,offset=offsets(q[0])
    diff=base-offset
    require(diff>0)
    yield signature(diff,time(start),time(start-diff*60),labels=(first+'.*'+home+r'.*saat geride.*'+home+'.*'+first,))
    require(len(re.findall(r'\d+',q[1]))==2 and 'toplantı' in q[1])
    start=read_time(q[1])
    yield signature(time(start),time(start-diff*60),labels=(home+r'.*'+first,))
    city=re.match(r"(\w+)'d[ae]",q[2])[1]
    remote,=offsets(q[2])
    require(len(re.findall(r'\d+',q[2]))==1 and city not in (home,first) and base>remote>=0)
    third=time(start-(base-remote)*60)
    yield signature(third,base,remote,base-remote,base-remote,dt,time(start),time(start-diff*60),third,
                    labels=(city+r'.*'+home+r' ile '+city+r'.*\d+ − \d+ = \d+ saat.*çıkar',date,
                            r'\| '+home+r' \|.*\| '+first+r' \|.*\| '+city+r' \|'))


def arithmetic(q,a):
    x,pct=qnums(q[0],2,'yalnızca sonucu','yüzde')
    def exact(result):
        def verify(text):
            require(clean(text)==result)
            return result
        return rule(verify,result)
    yield exact(formatted(x*pct/100))
    speed,minutes=qnums(q[1],2,r'saatte \d+ km',r'\d+ dakika','kaç km')
    yield exact(formatted(speed*minutes/60)+' km')
    x,=qnums(q[2],1,'karekök')
    root=isqrt(integer(x))
    require(root**2==x)
    yield exact(str(root))
    x,y,b,c=map(integer,qnums(q[3],4,r'\d+/\d+.*büyük.*\d+/\d+'))
    denom=lcm(y,c)
    left,right=x*(denom//y),b*(denom//c)
    require(left>right)
    diff=Fraction(left-right,denom)
    def compare(text):
        s=clean(text)
        terms(s,rf'^{x}/{y} daha büyük',rf'{x}/{y} = {left}/{denom}',rf'{b}/{c} = {right}/{denom}',
              rf'{x}/{y}.*{diff} daha büyük')
        require('küçük' not in s and 'değil' not in s and not re.search(r'[+-]|[×÷−]',s.replace('- ','')))
        require(numbers(s)==[x,y,x,y,left,denom,b,c,right,denom,left,right,x,y,diff.numerator,diff.denominator])
        return f'{left}/{denom} > {right}/{denom}'
    yield rule(compare,f'{x}/{y} > {b}/{c}, fark {diff}')


def raffle(q,a):
    total,limit=qnums(q[0],2,'dahil','kişilik','çekiliş','üst sınır','tl')
    total=integer(total)
    yield amount(total,limit,total*limit,units=((0,'kişi'),(1,'tl'),(2,'tl')),labels=('en fazla',))
    qnums(q[1],0,'çekiliş','adil')
    def method(text):
        s=clean(text)
        require(numbers(s)==[1,2,3,4])
        terms(s,'karıştır','herkes.*çeksin','kimse.*açıklamasın',
              'kendini çektiyse bütün isimleri geri toplayıp çekilişi baştan yapın')
        require('yapmayın' not in s and 'yalnızca o' not in s)
        return 'Gizlilik ve herkesi yeniden çekilişe alma koşulları'
    yield rule(method,'Kendini çeken olursa tam tekrar',True)
    lost,=qnums(q[2],1,'kişi katılmayacak','toplam','en fazla')
    n=total-integer(lost)
    require(n>=2)
    yield amount(total,lost,n,n,limit,n*limit,operations='−=×=',units=((2,'kişi'),(5,'tl')))
    qnums(q[3],0,'duyuru')
    yield amount(n,limit,units=((0,'kişi'),(1,'tl')),labels=('en fazla','gizli','kendi adını.*hep birlikte yeniden çek',),partial=True)


def excel(q,a):
    def formula(s,expected):
        formulae=re.findall(r'`(=[^`\n]+)`',s)
        require(formulae==[expected] and s.count('=')==1 and '~~~' not in s and '\x60\x60\x60' not in s)
    col=re.search(r'\b([a-z]) sütununda',q[0])[1].upper()
    qnums(q[0],0,'satış','toplam')
    rng=f'{col}:{col}'
    def check_all(t):
        formula(t,all_rows)
        terms(clean(t),col.lower()+' sütunundaki','toplar')
        cell=re.search(r'\b([A-Z]{1,3})([1-9]\d{0,6}) hücresine',t)
        require(not cell or (cell[1]!=col and int(cell[2])<=1048576))
        require(not numbers(t.replace(cell[0],'') if cell else t))
        return all_rows
    all_rows=f'=TOPLA({rng})'
    yield rule(check_all,all_rows)
    val,=qnums(q[1],1,"büyük","topla")
    limit=integer(val)
    def check_one(t):
        formula(t,one)
        require(numbers(t)==[val,val,val])
        terms(clean(t),'aşan','katılmaz')
        return one
    one=f'=ETOPLA({rng};">{limit}")'
    yield rule(check_one,one)
    repeated,=qnums(q[2],1,'şehir','büyük')
    other=re.search(r'\b([a-z]) sütununda şehir',q[2])[1].upper()
    require(other!=col and repeated==val)
    city=re.search(r"sadece (\w+)'d[ae]ki",q[2])[1]
    name=city[0].translate(str.maketrans('iı','İI')).upper()+city[1:]
    both=f'=ÇOKETOPLA({rng};{rng};">{limit}";{other}:{other};"{name}")'
    def check_both(t):
        formula(t,both)
        require(numbers(t)==[val,val])
        terms(clean(t),col.lower()+' sütunundaki.*aşmalı',other.lower()+' sütununda '+city)
        return both
    yield rule(check_both,both)


def sql(q,a):
    # Salt metin karşılaştırması. Yalnızca tek bir SELECT biçimi kabul edilir.
    qnums(q[0],0,'sql','tarih türünde','boş değer yok')
    table=re.match(r'([a-z_]+) adında bir tablo',q[0])[1]
    columns=re.search(r'sütunları ([a-z_]+), ([a-z_]+) ve ([a-z_]+)\.',q[0]).groups()
    require(len(set(columns))==3)
    def city(s):
        name=re.search(r"(\w+)'d[ae]ki",s)[1]
        return name[0].translate(str.maketrans('iı','İI')).upper()+name[1:]
    def expected(name,ordered=False):
        base=f"SELECT {', '.join(columns)} FROM {table} WHERE {columns[1]} = '{name}'"
        statement=base+(f' ORDER BY {columns[2]} DESC' if ordered else '')+';'
        def test(t):
            head,block,tail=t.strip().split(chr(96)*3)
            require(not head and block.startswith('sql\n') and ' '.join(block[4:].split())==statement)
            if tail:
                require(ordered and name in tail and 'DESC' in tail and 'ASC' not in tail and 'en eski' not in tail and
                        not re.search(r'\d|;|\b(?:select|drop|insert|update|delete|alter|exec)\b',tail,re.I))
            return statement
        return rule(test,statement)
    yield expected(city(q[0]))
    qnums(q[1],0,'yanlış','lazım')
    name=city(q[1])
    yield expected(name)
    qnums(q[2],0,'en yeni','en üstte','sıralan')
    require('en eski' not in q[2] and 'artan' not in q[2])
    yield expected(name,True)


def python_words(q,a):
    from .kelime_kodu import verify
    qnums(q[0],0,'değişken','fonksiyon','türkçe')
    def style(t):
        terms(clean(t),'türkçe ad','fonksiyon')
        require(not numbers(t) and chr(96)*3 not in t and 'ingilizce' not in clean(t))
        return 'Türkçe adlandırma isteği'
    yield rule(style,'Adlandırma tercihi',True)
    qnums(q[1],0,'liste','en uzun kelime','fonksiyon')
    yield rule(lambda t:verify(t,False),'İlk en uzun sözcük, boş listede None')
    qnums(q[2],0,'sınıfa','ekle','en uzun')
    yield rule(lambda t:verify(t,True),'Örneğe özel liste, ekleme ve en uzun sözcük')


# Etiket veya kayıt kimliği kullanılmaz. Konu işaretleri ve tur sayısı
# tanınırsa tüm zincir denetlenir. Eşleşmeyen diyaloglar eski yola döner.
RULES=(
    ('Okuma planı',book,3,('sayfalık','kitab','günde')),
    ('Alışveriş',fruit,3,('kg elma','muz','kilosu')),
    ('Otobüs kapasitesi',buses,3,('öğrenci','öğretmen','otobüs')),
    ('Bisiklet ve kamp',bike,4,('bisiklet','günde','km')),
    ('Fayans alanı',tiles,3,('fayans','zemin','cm')),
    ('Fatura payları',bills,4,('fatura','eşit','%')),
    ('Demleme oranı',coffee,4,('french press','sert')),
    ('Yerel saat',clocks,3,('utc','toplantı')),
    ('Kısa hesaplar',arithmetic,4,('yüzde','yalnızca sonucu')),
    ('Hediye çekilişi',raffle,4,('hediye','çekiliş')),
    ('Koşullu toplam',excel,3,('excel','sütun','satış')),
    ('Sorgu değiştirme',sql,3,('sql','sütun','tablo')),
    ('Türkçe Python adları',python_words,3,('python','fonksiyon','türkçe')),
)


def check(pairs):
    if not pairs or not all(isinstance(t,str) and 0<len(t)<=LIMIT for pair in pairs for t in pair):
        return
    q=[clean(t) for t,_ in pairs]
    a=[clean(t) for _,t in pairs]
    for name,fn,count,markers in RULES:
        if len(pairs)==count and all(k in q[0] for k in markers):
            break
    else:
        return
    reports=[]
    steps=fn(q,a)
    for n,(_,answer) in enumerate(pairs,1):
        info=dict(tur=n,sablon=name)
        if n>1 and fn!=arithmetic:
            info['dayanak']=n-1
            info['baglam_turlari']=list(range(1,n))
        try:
            require(not re.search(r'\b(?:vazgeçtim|hariç|unut|konuyu değiştir|iptal|geçersiz)\b',q[n-1]))
            require(not re.search(r'\b(?:değildir|yanlıştır|geçersizdir|hesaplanamaz)\b',a[n-1]))
            if fn not in (excel,sql,python_words):
                require(chr(96) not in answer and '~~~' not in answer)
            check_answer,expected,partial=next(steps)
            info.update(beklenen=expected[:600],calistirildi=False)
            result=check_answer(answer)
            info.update(okunan=result[:600],durum='gecti',kapsam='koşul' if partial else 'sonuç',
                        gerekce=('Yalnızca belirtilen koşul ve tutarlılık sınandı. ' if partial else 'Doğrulandı. ')+result[:300])
        except (ValueError,ArithmeticError,TypeError,IndexError,AttributeError,StopIteration,RecursionError,SyntaxError):
            reason='Girdiler, önceki koşullar veya soru biçimi doğrulanamadı.'
            if 'beklenen' in info:
                reason='Yanıtın biçimi veya hesaplanan değerler uyuşmuyor. Beklenen '+info['beklenen'][:180]
            reports.append(dict(info,durum='incele',gerekce=reason))
            reports.extend(dict(tur=k,durum='atla',gerekce='Önceki tur doğrulanamadı.') for k in range(n+1,count+1))
            return 'incele',f'{name} · {n}. tur · {reason}',dict(turlar=reports)
        reports.append(info)
    partial=sum(r['kapsam']=='koşul' for r in reports)
    note=f' {partial} turda yalnızca koşullar ve tutarlılık sınandı.' if partial else ''
    return 'gecti',f'{name} · {count} tur denetlendi.'+note,dict(turlar=reports)
