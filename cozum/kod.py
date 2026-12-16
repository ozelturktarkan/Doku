"""Python çıktısı soruları için kapalı kalıp listesi. Kaynak kodu yürütmez."""
from collections import Counter
import math
import re

from .ortak import Result, numbers, require

PROMPTS = (
    'Kodu çalıştırmadan, bu Python parçasının ne yazdıracağını ve nedenini açıkla.',
    'Aşağıdaki Python kodu ne yazdırır? Adım adım açıkla.',
    'Şu Python programını izleyerek tam çıktısını bul.',
)


def output(label, *lines):
    return Result('Python · '+label, '\n'.join(map(str,lines)),
                  'Kalıptaki verilerle çıktı satırları yeniden hesaplandı. Kod çalıştırılmadı.', 'code')


def strings(code):
    m=re.fullmatch(r's = "([\w ]+)"\nwords = s\.split\(\)\n(.+)',code,re.S)
    if not m:
        return
    text=m[1]
    words=text.split()
    require(words)
    # Yalnızca bilinen tam satırlar ve iki sınırlı parametreli biçim.
    operations={
        'print(words[0][::-1])':lambda:words[0][::-1],
        'print(words[-1].upper())':lambda:words[-1].upper(),
        'print(" ".join(sorted(words, key=len)[:2]))':lambda:' '.join(sorted(words,key=len)[:2]),
        'print("".join(w[0] for w in words))':lambda:''.join(w[0] for w in words),
        'print(len(words))':lambda:len(words),
        'print(max(words, key=len))':lambda:max(words,key=len),
        'print(s.title().split()[1])':lambda:text.title().split()[1],
    }
    result=[]
    for line in m[2].splitlines():
        if line in operations:
            result.append(operations[line]())
        elif sl:=re.fullmatch(r'print\(s\[(\d+):(\d+)\]\)',line):
            result.append(text[int(sl[1]):int(sl[2])])
        elif count:=re.fullmatch(r'print\(s\.count\("(\w)"\)\)',line):
            result.append(text.count(count[1]))
        else:
            return
    return output('Metin işlemleri',*result)


def recursion(code):
    m=re.fullmatch(r'def f\(([a-z, ]+)\):\n    return (.+)\n\nprint\(f\(([\d, ]+)\)\)',code)
    if not m:
        return
    args=numbers(m[3])
    require(all(0<=n<=10**8 for n in args))
    rule=m[1],m[2]
    if rule==('a, b','a if b == 0 else f(b, a % b)'):
        a,b=args
        return output('EBOB',math.gcd(a,b))
    if rule==('b, e','1 if e == 0 else b * f(b, e - 1)'):
        b,e=args
        require(e<=32)
        return output('Üs',b**e)
    if m[1]!='n':
        return
    n,=args
    if m[2]=='n if n < 10 else n % 10 + f(n // 10)':
        return output('Rakam toplamı',sum(map(int,str(n))))
    require(n<=100)
    if m[2]=='n if n < 2 else f(n - 1) + f(n - 2)':
        a,b=0,1
        for _ in range(n):
            a,b=b,a+b
        return output('Fibonacci',a)
    if m[2]=='1 if n <= 1 else n * f(n - 1)':
        return output('Faktöriyel',math.factorial(n))
    if m[2]=='[] if n == 0 else f(n - 1) + [n * n]':
        return output('Kareler',[x*x for x in range(1,n+1)])


def loops(code):
    m=re.fullmatch(r'total = (\d+)\nfor i in range\((\d+), (\d+)\):\n    if i % (\d+) == (\d+):\n'
                   r'        total \+= i \* (\d+)\n    else:\n        total -= (\d+)\nprint\(total\)',code)
    if m:
        start,lo,hi,div,rem,mult,sub=map(int,m.groups())
        require(hi-lo<=10000 and div>0)
        return output('Koşullu döngü',start+sum(i*mult if i%div==rem else -sub for i in range(lo,hi)))
    m=re.fullmatch(r'count = 0\nfor i in range\((\d+), (\d+)\):\n    for j in range\(i, (\d+)\):\n'
                   r'        if \(i \+ j\) % (\d+) == (\d+):\n            count \+= 1\nprint\(count\)',code)
    if m:
        low,high,end,div,rem=map(int,m.groups())
        require(high-low<=100 and end-low<=100 and div>0)
        return output('İç içe döngü',sum((i+j)%div==rem for i in range(low,high) for j in range(i,end)))
    m=re.fullmatch(r'n = (\d+)\nrev = 0\nwhile n > 0:\n    rev = rev \* 10 \+ n % 10\n    n //= 10\nprint\(rev\)',code)
    if m:
        return output('Sayıyı ters çevirme',int(m[1][::-1]))
    m=re.fullmatch(r'n = (\d+)\nsteps = 0\nwhile n != 1:\n    n = n // 2 if n % 2 == 0 else 3 \* n \+ 1\n'
                   r'    steps \+= 1\nprint\(steps\)',code)
    if m:
        n=int(m[1])
        require(n>0)
        for step in range(1000):
            if n==1:
                return output('Collatz',step)
            n=n//2 if n%2==0 else 3*n+1
        raise ValueError('Adım sınırı')


def solve(q):
    if not q.startswith(PROMPTS):
        return
    header,sep,body=q.partition('\n\n```python\n')
    if header not in PROMPTS or not sep or not body.endswith('\n```'):
        return
    code=body[:-4]
    require(len(code)<=1500 and not re.search(r'(?<!\w)0[0-9]+',code))
    if code.startswith('s = '):
        return strings(code)
    if code.startswith('def f('):
        return recursion(code)
    if code.startswith(('total = ','n = ','count = ')):
        return loops(code)
    m=re.fullmatch(r'nums = \[([\d, -]+)\]\nresult = \[x \* (\d+) for x in nums if x (?:> (\d+)|% (\d+) == (\d+))\]\n'
                   r'print\(result\)\nprint\(len\(result\), sum\(result\)\)',code)
    if m:
        xs=numbers(m[1])
        if m[3] is not None:
            selected=[x for x in xs if x>int(m[3])]
        else:
            selected=[x for x in xs if x%int(m[4])==int(m[5])]
        values=[int(m[2])*x for x in selected]
        return output('Liste süzme',values,f'{len(values)} {sum(values)}')
    m=re.fullmatch(r"scores = \[(.+)\]\nranked = sorted\(scores, key=lambda p: \(-p\[1\], p\[0\]\)\)\n"
                   r"print\(\[name for name, _ in ranked\[:(\d+)\]\]\)\nprint\(ranked\[-1\]\)",code)
    if m:
        require(m[1].startswith('(') and m[1].endswith(')'))
        pairs=[]
        for item in m[1][1:-1].split('), ('):
            person=re.fullmatch(r"'([\w ]+)', (\d+)",item)
            require(person)
            pairs.append((person[1],int(person[2])))
        pairs.sort(key=lambda p:(-p[1],p[0]))
        return output('Çok anahtarlı sıralama',[p[0] for p in pairs[:int(m[2])]],pairs[-1])
    m=re.fullmatch(r'text = "([\w ]+)"\ncounts = \{\}\nfor ch in text:\n    counts\[ch\] = counts\.get\(ch, 0\) \+ 1\n'
                   r'best = max\(counts, key=counts\.get\)\nprint\(sorted\(counts\.items\(\)\)\)\nprint\(best, counts\[best\]\)',code)
    if m:
        counts=Counter(m[1])
        best=counts.most_common(1)[0]
        return output('Harf sıklığı',sorted(counts.items()),f'{best[0]} {best[1]}')
