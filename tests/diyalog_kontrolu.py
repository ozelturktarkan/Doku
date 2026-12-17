"""İki turlu matematik sohbetlerinin bozulmuş kopyalarını bellekte dene."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import diyalog
import on_eleme


def check(texts):
    # Kimlik, kategori ve üst veri olmadan sınanır.
    d = dict(messages=[dict(role=r,content=t) for r,t in zip(
        ('user','assistant','user','assistant'),texts,strict=True)])
    return on_eleme.inspect(d,None,['hesap'])['durum']


def run(path):
    examples = []
    counts = Counter()
    with path.open(encoding='utf-8-sig') as f:
        for i,line in enumerate(f,1):
            d = json.loads(line)
            pairs = diyalog.turns(d)
            if not pairs or len(pairs)!=2 or d.get('category')!='math_reasoning':
                continue
            texts = [*pairs[0],*pairs[1]]
            examples.append((i,texts))
    if not examples:
        raise ValueError('İki turlu matematik sohbeti bulunamadı.')
    for i,texts in examples:
        if check(texts)!='gecti':
            raise AssertionError(f'Özgün sohbet doğrulanamadı · #{i}')
        counts['özgün sohbet'] += 1
        for j,field in ((1,'ilk sonuç'),(3,'takip yanıtı')):
            answer = texts[j]
            start = answer.rfind('Sonuç:') if j==1 else 0
            if start<0:
                raise ValueError(f'İlk yanıtın sonuç satırı yok · #{i}')
            for m in re.compile(r'\d+').finditer(answer,start):
                edited = texts.copy()
                edited[j] = answer[:m.start()]+str(int(m[0])+1)+answer[m.end():]
                if check(edited) not in ('ayir','incele'):
                    raise AssertionError(f'Değişen {field} gözden kaçtı · #{i}, konum {m.start()+1}')
                counts[field] += 1
        for other,sample in examples:
            if i==other or texts[0]==sample[0]:
                continue
            if check([*texts[:3],sample[3]]) not in ('ayir','incele'):
                raise AssertionError(f'Başka sorunun yanıtı kabul edildi · #{i} ve #{other}')
            counts['başka sorudan yanıt'] += 1
    return dict(counts)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),ensure_ascii=False))
