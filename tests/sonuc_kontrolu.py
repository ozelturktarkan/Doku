"""Birimli sonuç ve işlev örneklerini kimlik kullanmadan, bellekte bozarak sına."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cozum
import hesap
import on_eleme


def verify(q,a,mutations,counts):
    def inspect(text):
        return on_eleme.inspect(dict(soru=q,yanıt=text),None,['hesap','python'])
    good = inspect(a)
    if good['durum']!='gecti' or 'hesap' not in good['kontroller']:
        raise AssertionError('Özgün yanıt doğrulanmadı.')
    reference = good['kontroller']['hesap']['beklenen']
    for field,edited in mutations:
        bad = inspect(edited)
        check = bad['kontroller']['hesap']
        if edited==a or check['durum'] not in ('ayir','incele') or check.get('beklenen')!=reference:
            raise AssertionError('Değişiklik fark edilmedi veya beklenen değer değişti · '+field)
        if 'python' in bad['kontroller'] and bad['kontroller']['python']['durum']!='incele':
            raise AssertionError('Python denetimi geçersiz kodu kabul etti.')
        counts[field]+=1


def numbers(a):
    prefix,mark,answer = a.rpartition('**Cevap:**')
    if not mark:
        raise ValueError('Cevap alanı yok.')
    for m in re.finditer(hesap.DEGER,answer):
        v = str(hesap.sayı(m[0])+1)
        yield 'sayı',prefix+mark+answer[:m.start()]+v+answer[m.end():]
    yield 'birim veya etiket',a+' kg'


def functions(a):
    fence = chr(96)*3
    parts = a.split(fence)
    for i,field in [(1,'işlev'),(3,'örnek test')]:
        loc = parts[i].index('\n')+1
        for m in re.compile(r'\b[0-9]+\b').finditer(parts[i],loc):
            edited = parts.copy()
            edited[i] = parts[i][:m.start()]+str(int(m[0])+1)+parts[i][m.end():]
            yield field,fence.join(edited)
    yield 'ek ifade',a.replace('def ','import os\ndef ',1)
    yield 'ek blok',a+'\n'+fence+'python\npass\n'+fence


def run(path):
    counts = Counter()
    with path.open(encoding='utf-8-sig') as f:
        for i,line in enumerate(f,1):
            d=json.loads(line)
            if d.get('num_turns',1)!=1:
                continue
            q,a=on_eleme.pair(d)
            if not isinstance(q,str) or not isinstance(a,str):
                continue
            try:
                if 'Python fonksiyonu yazın' in q and cozum.fonksiyon.solve(q):
                    verify(q,a,functions(a),counts)
                    counts['özgün Python']+=1
                elif '**Cevap:**' in a:
                    ref=hesap.beklenen(q)
                    if ref and (ref[0] in hesap.BIRIMLER or ref[0] in hesap.IKILI):
                        verify(q,a,numbers(a),counts)
                        counts['özgün hesap']+=1
            except (ArithmeticError,ValueError,AssertionError) as error:
                raise AssertionError(f'Satır {i} · {error}') from error
    if not counts['özgün Python'] or not counts['özgün hesap']:
        raise ValueError('Her iki türde de örnek bulunmalı.')
    return dict(counts)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),ensure_ascii=False))
