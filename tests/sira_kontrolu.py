"""Özgün, ters ve karışık sırada içerik eşleşmelerini kıyasla. Dosyayı değiştirme."""
import hashlib
import json
from pathlib import Path
import random
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import benzer
import bicim
import ortak_metin


def signature(items):
    return hashlib.sha256(json.dumps(items,ensure_ascii=False).encode()).hexdigest()


def scan(raw,name,seq):
    start=time.monotonic()
    def rows():
        for j,num in enumerate(seq,1):
            d=json.loads(raw[num])
            d['id']=f'a{j:06d}'
            yield j,json.dumps(d,ensure_ascii=False),None

    def progress(*args):
        pass

    similar=benzer.build(rows(),bicim.pair,progress,len(seq))
    matches=[]
    for ix,(state,_,d) in similar.items():
        peers=[(seq[h['eslesen']-1]+1,h.get('benzerlik')) for h in d.get('eslesmeler',[])]
        matches.append((seq[ix-1]+1,state,d['tur'],seq[d['eslesen']-1]+1,d.get('benzerlik'),d.get('adet'),peers))
    matches.sort()
    found=ortak_metin.build(rows(),bicim.pair,ortak_metin.TOOLS,progress,len(seq))
    comparisons=[]
    for k,items in found.items.items():
        for ix,info in items.items():
            if info['adet']:
                pairs=[(seq[h['eslesen']-1]+1,h['tur'],h.get('benzerlik'),h.get('kelime'))
                       for h in found.result(k,ix)[2]['eslesmeler']]
                comparisons.append((k,seq[ix-1]+1,info['adet'],info['incele'],pairs))
    comparisons.sort()
    return dict(order=name,total=len(raw),similar=len(matches),
                warning_rows=sum(m[1]=='incele' for m in matches),
                pairs=sum(m[5] or 1 for m in matches if m[1]=='incele'),
                signature=signature(matches),overlap_signature=signature(comparisons),
                seconds=round(time.monotonic()-start,1))


def run(path):
    with path.open(encoding='utf-8-sig') as f:
        raw=list(f)
    seq=list(range(len(raw)))
    results=[scan(raw,'original',seq),scan(raw,'reverse',seq[::-1])]
    random.Random(1977).shuffle(seq)
    results.append(scan(raw,'random',seq))
    print(json.dumps(results,ensure_ascii=False,indent=2))
    for k in ('signature','overlap_signature'):
        if len({r[k] for r in results})!=1:
            raise AssertionError('Eşleşme dökümleri farklı · '+k)


if __name__=='__main__':
    run(Path(sys.argv[1]))
