"""Bölenleri deneyerek yapılan asallık kanıtı. Yanıttan sayı tahmin edilmez."""
import math
import re

from .ortak import Result, require


def solve(n):
    require(2 <= n <= 10**8)
    limit = math.isqrt(n)
    sieve = bytearray([1]) * (limit + 1)
    for p in range(2, math.isqrt(limit) + 1):
        if sieve[p]:
            for multiple in range(p*p, limit+1, p):
                sieve[multiple] = 0
    divisors = tuple(p for p in range(2, limit+1) if sieve[p])
    remainders = tuple(n % p for p in divisors)
    if 0 in remainders:
        factor = divisors[remainders.index(0)]
        expected = f'{n} asal değildir.'
        method = f'{n} = {factor} × {n//factor}. Sorunun asallık varsayımı yanlış.'
    else:
        expected = f'{n} asaldır.'
        method = (f'{limit}² < {n} < {limit+1}². {limit} sınırına kadar '
                  f'{len(divisors)} asal bölen adayı ve her bölümün kalanı doğrulandı.')
    return Result('Asallık', expected, method, 'prime_proof', (n,limit,divisors,remainders))


PROOF = re.compile(
    r'([0-9]+)(?:²|\^2) *< *([0-9]+) *< *([0-9]+)(?:²|\^2) olduğundan '
    r'([0-9]+) bileşik olsaydı ([0-9]+) veya daha küçük bir asal böleni olurdu\. '
    r'Denenmesi gereken asal sayılar ([0-9, ve]+)\. '
    r'Bu sayılara bölündüğünde kalanlar sırasıyla ([0-9, ve]+)\. '
    r'Hiçbir kalan sıfır olmadığı için [0-9]+ asaldır\.?'
)


def read_answer(a):
    m = re.search(r'\b([0-9]+ (?:asaldır|asal değildir))\.?\Z', ' '.join(a.split()))
    require(m)
    return m[1]+'.'


def read_list(s):
    require(re.fullmatch(r'[0-9]+(?:, *[0-9]+)*(?: ve [0-9]+)?',s))
    return tuple(map(int,re.split(r', *| ve ',s)))


def check_steps(sol,a):
    n,limit,divisors,remainders = sol.steps
    if 0 in remainders:
        return sol.method
    m = PROOF.fullmatch(' '.join(a.split()))
    if not m:
        return 'Sonuç doğru, ancak bölen denetiminin tüm adımları okunamadı.'
    if tuple(map(int,m.groups()[:5])) != (limit,n,limit+1,n,limit):
        return f'Karekök sınırı veya sayı uyuşmuyor. {limit}² < {n} < {limit+1}² olmalı.'
    tested,values = read_list(m[6]),read_list(m[7])
    if len(tested)!=len(divisors) or set(tested)!=set(divisors):
        return f'2 ile {limit} arasındaki {len(divisors)} asal aday birer kez denenmeli.'
    if len(values)!=len(tested):
        return 'Bölen ve kalan sayıları uyuşmuyor.'
    expected = dict(zip(divisors,remainders))
    for p,r in zip(tested,values):
        if expected[p] != r:
            return f'{n} sayısının {p} ile bölümünden kalan {expected[p]} olmalı. Yanıtta {r} yazıyor.'
