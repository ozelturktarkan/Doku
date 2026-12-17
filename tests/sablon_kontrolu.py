"""Gerçek yanıtı ve tek sonucu değiştirilmiş kopyasını bellekte karşılaştır."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import on_eleme


def degistir(yanit):
    if 'Denenmesi gereken asal sayılar ' in yanit and yanit.endswith(' asaldır.'):
        return yanit.removesuffix(' asaldır.')+' asal değildir.'
    if yanit.startswith('Çıktı:\n```'):
        return re.sub(r'^(Çıktı:\n```(?:text)?\n)',r'\g<1>0',yanit,count=1)
    if yanit.startswith(('Evet, çıkarım','Hayır, çıkarım')):
        return ('Hayır, çıkarım geçersizdir.' if yanit.startswith('Evet') else
                'Evet, çıkarım geçerlidir.')+yanit.partition('.')[2]
    if yanit.startswith(('Evet.','Hayır.')):
        return ('Hayır.' if yanit.startswith('Evet') else 'Evet.')+yanit.partition('.')[2]
    if '- A ∪ B = {' in yanit:
        return yanit.replace('- A ∪ B = {','- A ∪ B = {99999999, ',1)
    if 'Sıralı liste: [' in yanit:
        return yanit.replace('Sıralı liste: [','Sıralı liste: [99999999, ',1)
    prefix,mark,last=yanit.rpartition('Sonuç: ')
    if not mark:
        raise ValueError('Sonuç alanı bulunamadı.')
    if ' → ' in last:
        first,second,*rest=last.split(', ')
        a,b=first.split(' → ')
        c,d=second.split(' → ')
        value=', '.join([a+' → '+d,c+' → '+b,*rest])
    elif re.search('[0-9]',last):
        value=re.sub(r'[0-9]+(?!.*[0-9])',lambda m:str(int(m[0])+1),last,count=1)
    else:
        value={'Doğru':'Yanlış','Yanlış':'Doğru','Pazartesi':'Salı','Salı':'Çarşamba',
               'Çarşamba':'Perşembe','Perşembe':'Cuma','Cuma':'Cumartesi','Cumartesi':'Pazar',
               'Pazar':'Pazartesi'}.get(last,last+'X')
    return prefix+mark+value


def dene(path):
    base=Counter()
    changed=Counter()
    templates=set()
    with path.open(encoding='utf-8-sig') as f:
        for i,line in enumerate(f,1):
            row=json.loads(line)
            if row.get('category') not in on_eleme.cozum.TEMPLATES:
                continue
            q,a=on_eleme.pair(row)
            altered=degistir(a)
            if a==altered:
                raise ValueError(f'Satır {i} için farklı yanıt üretilemedi.')
            def kontrol(answer):
                d=dict(soru=q,yanıt=answer,category=row['category'])
                report=on_eleme.inspect(d,None,['hesap'])
                return report['kontroller']['hesap']
            original,bad=kontrol(a),kontrol(altered)
            if not original.get('cozuldu') or original.get('beklenen')!=bad.get('beklenen'):
                raise AssertionError(f'Satır {i} için aynı bağımsız sonuç alınamadı.')
            templates.add(original['sablon'])
            base[original['durum']]+=1
            changed[bad['durum']]+=1
    return dict(toplam=sum(base.values()),sablon=len(templates),ozgun=base,degistirilmis=changed)


if __name__=='__main__':
    result=dene(Path(sys.argv[1]))
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if result['toplam']==0 or result['ozgun']['gecti']!=result['toplam'] or result['degistirilmis']['gecti']:
        raise SystemExit(1)
