"""Gerçek JSON onarım sorularını ve bozulan kopyalarını diske yazmadan sına."""
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import on_eleme


def dene(path):
    groups=Counter()
    rejected=Counter()
    items=0
    with Path(path).open(encoding='utf-8') as f:
        for n,line in enumerate(f,1):
            row=json.loads(line)
            if row.get('subcategory')!='json_repair':
                continue
            q,a=on_eleme.pair(row)
            result=on_eleme.json_answer(q,a)
            if not result or result[0]!='gecti' or len(result)<3:
                raise ValueError(f'Gerçek onarım doğrulanamadı · satır {n}')
            explained=a.startswith('```json\n')
            mode='aciklamali' if explained else 'sade'
            if result[2]['onarim']!=mode:
                raise ValueError(f'Yanlış çıktı biçimi · satır {n}')
            groups[mode]+=1
            items+=result[2].get('dogrulanan_madde',0)
            raw=a.split('```json\n',1)[1].split('\n```',1)[0] if explained else a
            obj=json.loads(raw)
            key=next(k for k,v in obj.items() if isinstance(v,str))
            bad_obj=dict(obj)
            bad_obj[key]+=' (değişti)'
            changed=json.dumps(bad_obj,ensure_ascii=False)
            del bad_obj[key]
            missing=json.dumps(bad_obj,ensure_ascii=False)
            dupe='{'+json.dumps(key)+':null,'+raw.lstrip()[1:]
            variants={
                'deger':a.replace(raw,changed,1),
                'eksik_alan':a.replace(raw,missing,1),
                'yinelenen_anahtar':a.replace(raw,dupe,1),
                'fazla_metin':a+'\nEk metin',
            }
            if explained:
                variants.update(eksik_madde=a.rsplit('\n',1)[0],
                                yanlis_aciklama=a.rsplit('\n',1)[0]+'\n- Değerler silindi.',
                                ikinci_blok=a+'\n```json\n{}\n```')
            else:
                variants['gereksiz_blok']='```json\n'+a+'\n```'
            for name,bad in variants.items():
                check=on_eleme.json_answer(q,bad)
                if bad==a or not check or check[0] not in ('incele','ayir'):
                    raise ValueError(f'Hata atlandı · {name} · satır {n}')
                rejected[name]+=1
    if not groups:
        raise ValueError('JSON onarım örneği bulunamadı.')
    return dict(dogrulanan=groups,madde=items,yakalanan=rejected,toplam=sum(rejected.values()))


if __name__=='__main__':
    print(json.dumps(dene(sys.argv[1]),ensure_ascii=False))
