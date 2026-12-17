"""Modelsiz sonuç doğrulama. Çözüm önce yalnızca sorudan üretilir."""
from fractions import Fraction
import re

from . import asallik, matematik, mantik, islemler, kod, fonksiyon
from .ortak import numbers, require

NUMBER=re.compile(r'-?[0-9]+(?:[.,/][0-9]+)?')
LONG_NUMBER=re.compile('[0-9]{13,}')
TEMPLATES=('math_reasoning','logic_reasoning')


def solve(q):
    if not isinstance(q,str) or len(q)>2048 or LONG_NUMBER.search(q):
        return
    q=q.strip().replace('\r\n','\n')
    if q.startswith(kod.PROMPTS):
        return kod.solve(q)
    if 'Python fonksiyonu yazın' in q:
        return fonksiyon.solve(q)
    return mantik.solve(q) or islemler.solve(q) or matematik.solve(q)


def canonical(s):
    """Kesir ile ondalık gösterimi aynı değerde karşılaştır. Etiket ve birimleri sakla."""
    s=' '.join(s.replace('−','-').split()).removesuffix('.')
    def number(match):
        require(len(match[0])<=100)
        return str(Fraction(match[0].replace(',','.')))
    return NUMBER.sub(number,s)


def final_line(a):
    lines=re.findall(r'^Sonuç:\s*([^\n]+)$',a,re.M)
    require(len(lines)<=1)
    if lines:
        require(a.endswith(lines[0]))
        return lines[0]
    require('\n' not in a)
    return a


def read_sets(a):
    labels=('A ∪ B','A ∩ B','A \\ B','B \\ A','A △ B')
    values={}
    for line in a.splitlines():
        if not line.startswith('- '):
            continue
        label,_,tail=line[2:].partition(' = ')
        require(label in labels and label not in values)
        t=re.fullmatch(r'(∅|\{[0-9, -]*\})(?: \([^)]*\))?',tail.rsplit(' = ',1)[-1])
        require(t)
        vals=[] if t[1] in ('∅','{}') else numbers(t[1][1:-1])
        require(len(vals)==len(set(vals)))
        values[label]='{'+', '.join(map(str,sorted(vals)))+'}' if vals else '∅'
    return ' · '.join(values[label] for label in labels)


def read_answer(solution, a):
    mode=solution.mode
    if mode=='prime_proof':
        return asallik.read_answer(a)
    if mode=='code':
        # Çıktının başında veya sonunda anlamlı boşluklar olabilir.
        m=re.match(r'Çıktı:\n```(?:text)?\n(.*?)\n```(?:\n|$)',a,re.S)
        require(m)
        return m[1]
    if mode=='bubble':
        m=re.search(r'^Sıralı liste: (\[[0-9, -]+\])(?:\.|$)',a,re.M)
        require(m)
        return m[1]
    if mode=='sets':
        return read_sets(a)
    if mode=='syllogism':
        m=re.match(r'(Evet|Hayır), çıkarım (geçerli|geçersiz)dir\.',a)
        if not m:
            require(a in ('Evet','Hayır'))
            return a
        require((m[1]=='Evet')==(m[2]=='geçerli'))
        return m[1]
    if mode=='conditional':
        m=re.match(r'(Evet|Hayır)\.',a)
        terms=[t for t in mantik.FORMS if t in a]
        require(m and len(terms)==1)
        return m[1]+' · '+terms[0]
    return final_line(a)


def check_steps(solution, a):
    if solution.mode=='prime_proof':
        return asallik.check_steps(solution,a)
    if solution.mode=='bits':
        pairs=re.findall(r'^\s*(\d+) = ([01]+)$',a,re.M)
        lines=re.findall(r'^(AND|OR|XOR) += ([01]+) = (\d+)$',a,re.M)
        if (len(pairs)!=2 or len(lines)!=3 or [x[0] for x in lines]!=['AND','OR','XOR']
                or any(len(bits)>64 or int(bits,2)!=value or int(dec)!=value
                       for (dec,bits),value in zip(pairs+[(c,b) for _,b,c in lines],solution.steps))):
            return 'İkilik basamaklar, girdiler veya ara değerler uyuşmuyor.'
    if solution.mode=='binary':
        entries=re.findall(r'^- lo = (\d+), hi = (\d+), mid = (\d+): arr\[(\d+)\] = (-?\d+)',a,re.M)
        actual=tuple(tuple(map(int,row)) for row in entries)
        if actual!=solution.steps:
            return 'İkili aramanın lo, hi, mid veya dizi değerlerini kontrol edin.'
    if solution.mode=='bubble':
        entries=re.findall(r'^- (\d+)\. geçiş: (\[[0-9, -]+\]) \((\d+) yer değiştirme\)',a,re.M)
        actual=tuple((int(i),xs,int(n)) for i,xs,n in entries)
        if actual!=solution.steps:
            return 'Sıralama geçişleri veya takas sayıları uyuşmuyor.'


def compare(sol,actual,a):
    expected=sol.expected
    mode=sol.mode
    if mode=='storage':
        # Çıkarılanlar ile son içerik birbirinden bağımsız iki liste.
        actual=actual.replace('sırasıyla: yok;', 'sırasıyla: [];').replace('son içerik: boş','son içerik: []')
        same=expected.rstrip('.')==actual.rstrip('.')
    elif mode in ('code','clock','word','sets','syllogism','conditional','bubble'):
        same=expected==actual
    elif mode=='assignment':
        same=sorted(expected.split(', '))==sorted(actual.split(', '))
    elif mode=='hex':
        same=expected.upper()==actual.upper()
    elif mode=='roots':
        same=sorted(canonical(expected).split(', '))==sorted(canonical(actual).split(', '))
    elif mode=='factors':
        same=expected.removesuffix('.')==actual.removesuffix('.')
    else:
        same=canonical(expected)==canonical(actual)
    if not same:
        # Başka bir anlatım, eşdeğer çarpan sırası veya başka bir dizi kuralı mümkün.
        comparable=mode in ('code','sets','syllogism','conditional','bubble','clock','prime_proof') or (
            mode not in ('series','factors') and
            NUMBER.sub('#',expected.rstrip('.'))==NUMBER.sub('#',actual.rstrip('.')))
        state='ayir' if comparable else 'incele'
        return state,f'Beklenen “{expected[:185]}”, okunan “{actual[:185]}”.'
    if mode=='reduced' and actual.removesuffix('.').replace('−','-')!=expected:
        return 'incele',f'Değer eşit. İstenen sade biçim {expected}.'
    problem=check_steps(sol,a)
    if problem:
        return 'incele',problem
    return 'gecti',f'{sol.method} Sonuç · {expected[:210]}'


def check(q,a):
    try:
        sol=solve(q)
    except (ValueError,ArithmeticError,KeyError,IndexError):
        return 'incele','Soru kalıbının değerleri veya tek çözüm koşulu doğrulanamadı.',{'cozuldu':False}
    if sol is None:
        return None
    if sol.mode=='function':
        return fonksiyon.check(sol,a)
    detail=dict(sablon=sol.name,cozuldu=True,beklenen=sol.expected[:600])
    try:
        require(isinstance(a,(str,int,float)) and not isinstance(a,bool) and len(str(a))<=16384)
        text=str(a).strip().replace('\r\n','\n')
        actual=read_answer(sol,text)
        detail['okunan']=actual[:600]
        state,why=compare(sol,actual,text)
    except (ValueError,ArithmeticError,KeyError,IndexError):
        state,why='incele',f'Yanıt güvenle ayrıştırılamadı. Beklenen sonuç · {sol.expected[:200]}'
    return state,sol.name+' · '+why,detail
