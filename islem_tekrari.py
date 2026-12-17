"""Aynı görevi ve aynı girdileri farklı sözlerle sunan soruları gruplar."""
from collections import defaultdict
import json
import re
import unicodedata

from ad_tekrari import standalone
import cozum
import diyalog
import hesap
import odeme
from veri import wrap


def other(q):
    """İkinci çözücünün tanıdığı kalıplar. Hesaplanan sonuç anahtara girmez."""
    order = odeme.purchase(q)
    if order:
        if order['unknown']:
            return
        items = [(int(order['count']),odeme.cents(order['price']))]
        if order['price2']:
            items.append((int(order['count2']),odeme.cents(order['price2'])))
        return 'Para üstü (kuruş)',(tuple(sorted(items)),odeme.cents(order['paid']))
    result = hesap.beklenen(q)
    if not result:
        return
    name = result[0]
    if name=='Gün farkı':
        return 'Takvim farkı',tuple(hesap.tarih(*d) for d in re.findall(hesap.TARIH,q))
    if name=='Denklem sistemi':
        equations = []
        for line in q.splitlines()[1:]:
            eq = re.fullmatch(r'(-?\d*)x ([+-]) (\d*)y = (-?\d+)',line)
            if not eq:
                return
            left,sign,right,total = eq.groups()
            equations.append((hesap.katsayı(left),hesap.katsayı(sign+right),int(total)))
        return name,tuple(sorted(equations))
    if name=='Denklem':
        parts = q.partition(': ')[2].split(' = ')
        sides = []
        for side in parts:
            m = re.fullmatch(r'(-?\d*)x ([+-]) (\d+)',side)
            if not m:
                return
            sides.append((hesap.katsayı(m[1]),int(m[2]+m[3])))
        return name,tuple(sorted(sides))
    if name=='Dört işlem':
        x,op,y = re.match(r'(-?\d+)\s*([+*×÷/-])\s*(-?\d+)',q).groups()
        op = op.replace('*','×').replace('/','÷')
        values = (int(x),int(y))
        return name,(op,*sorted(values)) if op in ('+','×') else (op,*values)
    if name not in ('EBOB ve EKOK','Musluk','Ortalama hız','Yaş','Birikim',
                    'Tarif ölçekleme','İndirim ve KDV','Bileşik faiz','Birim dönüşümü'):
        return
    if name=='Birim dönüşümü':
        value,source,target = re.fullmatch(hesap.SAYI+r' (\w+) kaç (\w+) eder\?',q).groups()
        return name,(hesap.sayı(value),source,target)
    values = tuple(map(hesap.sayı,re.findall(hesap.SAYI,q)))
    if name in ('EBOB ve EKOK','Musluk'):
        return name,tuple(sorted(values))
    if name=='Ortalama hız':
        # Her uzaklık kendi hızına bağlı kalmalı. Yalnızca etaplar yer değişebilir.
        return name,tuple(sorted((values[:2],values[2:])))
    return name,values


def signature(d,pair):
    # Bağımsız ilk soru tek başına karşılaştırılabilir. Sonraki iletiler grup anahtarı değil.
    if diyalog.turns(d):
        d = dict(d,messages=d['messages'][:2])
    if not standalone(d):
        return
    q,a = pair(d)
    if (not isinstance(q,str) or len(q)>2048 or not re.search('[0-9]',q)
            or cozum.LONG_NUMBER.search(q) or not isinstance(a,(str,int,float)) or isinstance(a,bool)
            or not str(a).strip() or any(c in q for c in ('\x60','<tool','<function'))):
        return
    text = unicodedata.normalize('NFC',q).replace('’',"'").replace('−','-')
    q = '\n'.join(' '.join(s.split()) for s in text.splitlines() if s.strip())
    try:
        sol = cozum.solve(q)
        if sol:
            if not sol.inputs:
                return
            key = sol.name,sol.inputs
        else:
            key = other(q)
    except (ValueError,ArithmeticError,IndexError,KeyError,RecursionError):
        return
    if key:
        return key,q


def display(name,values):
    if name=='Ortak iş':
        return f'{values[0]} ve {values[1]} gün'
    if name=='İndirim':
        return f'{values[0]} TL, %{values[1]} indirim'
    if name=='Yaş oranı':
        return f'{values[0]} kat, {values[1]} yıl sonra toplam {values[2]} yaş'
    if name=='Geri koymadan çekiliş':
        return f'{values[0]} kırmızı, diğer renklerde {values[1]} ve {values[2]} bilye'
    if name=='Kombinasyon ve permütasyon':
        return f'C({values[0]}, {values[1]}) ve P({values[0]}, {values[1]})'
    if name=='Yüzde değişimi':
        return f'{values[0]} → {values[1]}'
    if name=='Oranla paylaşım':
        return f'{values[0]} TL, paylar '+':'.join(map(str,values[1]))
    if name=='İkinci derece denklem':
        return 'x², x ve sabit terim katsayıları '+', '.join(map(str,values))
    return ', '.join(map(str,values))


def build(rows,pair,progress,total):
    buckets = defaultdict(dict)
    matches = {}
    for i,(r,body,err) in enumerate(rows,1):
        if i%512==0:
            progress(i,total,'İşlemler ve girdileri karşılaştırılıyor')
        if err and err.startswith('JSON ·'):
            continue
        item = signature(wrap(json.loads(body)),pair)
        if not item:
            continue
        key,q = item
        # Aynı soru metninin kopyaları tam tekrar ve farklı yanıt denetimlerinde.
        ref = buckets[key].setdefault(q,r)
        reason = ('Aynı işlem ve girdilerle farklı bir soru bulunmadı.' if ref==r else
                  f'Soru metni #{ref} ile aynı. Tam tekrar ve benzer kayıt denetimlerine bakın.')
        matches[r] = ('gecti',reason)
    for (name,values),group in buckets.items():
        if len(group)<2:
            continue
        members = list(group.values())
        first = members[0]
        inputs = display(name,values)[:240]
        for r in members:
            ref = members[1] if r==first else first
            info = dict(grup=first,adet=len(members),eslesen=ref,ilk=r==first,
                        islem=name,girdiler=inputs,
                        oneri='Farklı anlatımları ve çözüm adımlarını karşılaştırın. İlk satır yalnızca karşılaştırma örneğidir.')
            reason = f'{name} · {inputs}. #{first} ile başlayan grupta aynı girdilerle {len(members)} farklı soru var.'
            matches[r] = ('gecti' if r==first else 'incele',reason,info)
    return matches
