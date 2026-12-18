"""Yerel örnekleri değiştirmeden tur, bağlam ve sayı bozulmalarını dene."""
from collections import Counter
from pathlib import Path
import json
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import diyalog
from cozum import sohbet


def run(path):
    count=Counter()
    misses=[]
    examples=[]
    with Path(path).open(encoding='utf-8-sig') as f:
        for row,line in enumerate(f,1):
            pairs=diyalog.turns(json.loads(line))
            if not pairs or not sohbet.check(pairs):
                continue
            report=sohbet.check(pairs)
            if report[0]!='gecti':
                raise AssertionError(f'{row}. kayıt doğrulanamadı · {report[1]}')
            examples.append((row,pairs))
            count['kayıt']+=1
            count['tur']+=len(pairs)
            for step in report[2]['turlar']:
                count[step['kapsam']]+=1
    if not examples:
        raise ValueError('Tanınan örnek bulunamadı.')

    def mutation(kind,slot,replacement):
        modified=list(pairs)
        msg=list(pairs[n])
        msg[slot]=replacement
        modified[n]=tuple(msg)
        res=diyalog.check(modified,True)
        if not res or res[0] not in ('incele','ayir'):
            misses.append([row,n+1,kind,replacement[:130]])
        count[kind]+=1

    for row,pairs in examples:
        for n,(q,a) in enumerate(pairs):
            for slot,text in enumerate((q,a)):
                for m in re.finditer(r'[0-9]+',text):
                    x=str(int(m[0])+1).zfill(len(m[0]))
                    # Örnek çıkış hücresini aynı sütunda taşımak geçerli.
                    changed=text[:m.start()]+x+text[m.end():]
                    if slot and text[m.end():].startswith(' hücresine') and '=TOPLA(' in text:
                        copy=pairs.copy()
                        copy[n]=(q,changed)
                        if diyalog.check(copy,True)[0]!='gecti':
                            raise AssertionError('Geçerli hücre reddedildi')
                        count['geçerli değişiklik']+=1
                    else:
                        mutation(('soru sayısı','yanıt sayısı')[slot],slot,changed)
            mutation('fazladan sonuç',1,a+' Sonuç 98765.')
            for _,other in examples:
                if other!=pairs:
                    mutation('başka konuşma',1,other[min(n,len(other)-1)][1])
            for j,(_,answer) in enumerate(pairs):
                if j!=n:
                    mutation('başka tur',1,answer)
    if misses:
        raise AssertionError(f'Gözden kaçan {len(misses)} değişiklik · {misses[:20]}')
    return dict(count)


if __name__=='__main__':
    print(json.dumps(run(sys.argv[1]),ensure_ascii=False,indent=2))
