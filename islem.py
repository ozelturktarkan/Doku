"""Filtreler, sayımlar, geri alınabilir işlemler, karşılaştırma ve aktarım."""
import copy
import csv
from itertools import zip_longest
import json
import re
import time
import uuid

import kalite
from veri import (OUT, TMP, MISSING, blank, connect, describe, dump, encode, escape, finish_meta,
                  get, leaves, meta, parse, pick, put, refs, scope, string, tokens, track,
                  refresh_issues, unpack, wrap, LIMIT)


def pattern(p):
    term = str(p.get('term', ''))
    if not term:
        raise ValueError('Aranacak metni girin.')
    exp = term if p.get('regex') else re.escape(term)
    if p.get('whole'):
        exp = r'(?<!\w)(?:' + exp + r')(?!\w)'
    try:
        return re.compile(exp, re.MULTILINE | (0 if p.get('case') else re.I))
    except re.error as ex:
        raise ValueError('Geçersiz düzenli ifade: ' + str(ex)) from ex


def condition(p):
    op = p.get('op', 'contains')
    term = str(p.get('term', ''))
    path = tokens(p.get('field', ''))
    rx = pattern(p) if op in ('contains','excludes') else None
    if op not in ('issues','broken','contains','excludes','eq','blank','missing','filled','gt','lt','gte','lte','row'):
        raise ValueError('Koşul tanınmadı.')
    if op in ('gt', 'lt', 'gte', 'lte'):
        number = float(term)
    if op == 'row':
        match = re.fullmatch(r'(\d+)(?:\s*-\s*(\d+))?', term.strip())
        if not match:
            raise ValueError('Kayıt numarası veya aralık girin. Örnek: 20-50')
        lo, hi = int(match[1]), int(match[2] or match[1])
    def test(v):
        if op == 'blank':
            return blank(v)
        if op == 'filled':
            return not blank(v)
        if op == 'eq':
            return string(v) == term if p.get('case') else string(v).casefold() == term.casefold()
        if rx:
            return bool(rx.search(string(v)))
        try:
            a = float(v)
        except (ValueError, TypeError, OverflowError):
            return False
        return {'gt': a>number, 'lt': a<number, 'gte': a>=number, 'lte': a<=number}[op]
    def check(r, x, err):
        if op == 'issues':
            return bool(err)
        if op == 'broken':
            return bool(err and err.startswith('JSON ·'))
        if op == 'row':
            return lo <= r <= hi
        it = refs(x, path) if path else leaves(x)
        found = False
        for _, _, v in it:
            found = True
            if op == 'missing':
                return False
            if test(v):
                return op != 'excludes'
        return op in ('excludes', 'missing') or op == 'blank' and not found
    return check


def search(c, p, m, progress):
    rules = p.get('rules', [])
    tests = [condition(rule) for rule in rules]
    c.execute('DELETE FROM hits')
    if not tests:
        c.execute("DELETE FROM info WHERE k='filter'")
        return describe(c)
    combine = any if p.get('join') == 'or' else all
    count = 0
    insert = c.cursor()
    for i, (r, body, err) in enumerate(c.execute('SELECT * FROM rows ORDER BY r'),1):
        x = wrap(json.loads(body))
        if combine(test(r, x, err) for test in tests):
            count += 1
            insert.execute('INSERT INTO hits VALUES(?,?)', (count, r))
        if i % 512 == 0:
            progress(i, m['count'], 'Aranıyor')
    put(c, 'filter', dict(id=uuid.uuid4().hex[:12], count=count, rules=rules, join=p.get('join','and')))
    return describe(c)


def frequency(c, p, m, progress):
    path = tokens(p['field'])
    if not path:
        raise ValueError('Sayılacak alanı seçin.')
    sql, n = scope(c, p, m)
    c.execute('CREATE TEMP TABLE freq (v TEXT PRIMARY KEY, n INTEGER) WITHOUT ROWID')
    count = missing = empty = 0
    cur = c.cursor()
    for i, (_, body, _) in enumerate(c.execute(sql),1):
        seen = False
        for _, _, value in refs(wrap(json.loads(body)), path):
            seen = True
            count += 1
            empty += int(blank(value))
            cur.execute('INSERT INTO freq VALUES(?,1) ON CONFLICT(v) DO UPDATE SET n=n+1', (dump(value),))
        missing += int(not seen)
        if i % 512 == 0:
            progress(i, n, 'Değerler sayılıyor')
    top = c.execute('SELECT substr(v,1,300),n FROM freq ORDER BY n DESC LIMIT 50').fetchall()
    return dict(top=top, distinct=c.execute('SELECT count(*) FROM freq').fetchone()[0],
                count=count, missing=missing, empty=empty)


def transform(p, lookup=None):
    op, field = p['op'], p.get('field','')
    path = tokens(field)
    if op in ('rename','drop','number','fill','move') and not path:
        raise ValueError('Bir alan seçin veya alan adı yazın.')
    if op == 'replace':
        rx = pattern(p)
        replacement = p.get('replacement','')
        if not p.get('regex'):
            replacement = lambda _: p.get('replacement','')
    if op == 'number':
        start, step, pad = [int(p[k]) for k in ('start','step','pad')]
        if not 0 <= pad <= 30:
            raise ValueError('Basamak sayısı 0–30 olmalı.')
    if op in ('rename','move') and not p.get('target','').strip():
        raise ValueError('Hedef adı girin.')
    if op == 'fill':
        fill = parse(p['value']) if p.get('typed') else p['value']
    if op == 'ai':
        from model import assistant
        return assistant(p, lookup)
    def run(x, i, r, err):
        if op == 'edit':
            return parse(p['body'])
        if op == 'delete':
            return MISSING
        if err and err.startswith('JSON ·'):
            return x
        root = not isinstance(x, dict)
        d = wrap(x)
        if op == 'replace':
            for obj, k, v in (refs(d, path) if path else leaves(d)):
                if isinstance(v, str):
                    obj[k] = rx.sub(replacement, v)
                elif isinstance(v, (list,dict)):
                    for parent, key, text in leaves(v):
                        if isinstance(text, str):
                            parent[key] = rx.sub(replacement, text)
        elif op == 'drop':
            for parent, k, _ in reversed(list(refs(d, path))):
                del parent[k]
        elif op == 'rename':
            target = p['target'].strip()
            for obj, k, v in list(refs(d, path)):
                if not isinstance(obj, dict):
                    raise ValueError('Yalnızca nesne anahtarlarına ad verilebilir.')
                if target in obj and target != k:
                    raise ValueError('Hedef alan zaten var: '+target)
                new = {target if name == k else name: val for name,val in obj.items()}
                obj.clear()
                obj.update(new)
        elif op == 'move':
            for obj, k, v in list(refs(d, path)):
                if not isinstance(obj, dict):
                    raise ValueError('Nesne alanı seçin.')
                target = p['target']
                if target == k or target not in obj:
                    continue
                items = [(key,val) for key,val in obj.items() if key != k]
                pos = [key for key,_ in items].index(target)
                items.insert(pos + int(p.get('after',False)), (k,v))
                obj.clear()
                obj.update(items)
        elif op in ('number','fill'):
            for obj,k,v in refs(d, path, True):
                if op == 'fill':
                    if blank(v):
                        obj[k] = fill
                else:
                    num = start+(i-1)*step
                    obj[k] = num if p.get('numeric') else p.get('prefix','')+str(num).zfill(pad)+p.get('suffix','')
        else:
            raise ValueError('Geçersiz düzenleme.')
        return unpack(d,root)
    return run


def arrange(m,p):
    order = list(m['fields'])
    key = p.get('field','')
    if key not in order:
        return
    if p['op'] == 'rename':
        old = tokens(key)[-1]
        new = key[:-len(escape(old))] + escape(p['target'].strip())
        if new in order and key != new:
            order.remove(new)
            order.insert(order.index(key),new)
    elif p['op'] == 'move':
        dest = escape(p['target'])
        if dest in order and dest != key:
            order.remove(key)
            order.insert(order.index(dest)+int(p.get('after', False)),key)
    m['fields'] = {k: m['fields'][k] for k in order}


def sample(value):
    if value is MISSING:
        return '∅'
    text = json.dumps(value, ensure_ascii=False, indent=2)
    return text if len(text) <= 4000 else text[:4000] + '\n…'


def mutate(c, p, m, progress):
    op = p['op']
    preview = bool(p.get('preview'))
    saved = copy.deepcopy(m)
    scoring = op=='ai' and p.get('task')=='score'
    stats = dict(scored=0, rejected=0, broken=0, missing=0) if scoring else {}
    if op == 'undo':
        last = get(c, 'last')
        if not last:
            raise ValueError('Geri alınacak işlem yok.')
        c.execute('DELETE FROM rows WHERE r IN (SELECT r FROM undo WHERE body IS NULL)')
        c.execute('INSERT OR REPLACE INTO rows SELECT * FROM undo WHERE body IS NOT NULL')
        c.execute('DELETE FROM undo')
        c.execute("DELETE FROM info WHERE k='last'")
        old = last['before']
        old['rev'] = m['rev']
        refresh_issues(c,old)
        finish_meta(c, old)
        return dict(meta=describe(c), changed=last['changed'])
    if op == 'add':
        value = parse(p['body'])
        r = m['max']+1
        c.execute('DELETE FROM undo')
        c.execute('INSERT INTO undo VALUES(?,NULL,NULL)', (r,))
        c.execute('INSERT INTO rows VALUES(?,?,?)', (r,encode(value),track(m,wrap(value))))
        count = 1
    else:
        if op == 'edit' and (p.get('scope') != 'selected' or len(p['ids']) != 1):
            raise ValueError('Düzenleme için tek bir kayıt seçin.')
        sql, n = scope(c, p, m)
        lookup = kalite.duplicates(c,p,progress,m['count'],sql) if scoring else None
        run = transform(p,lookup)
        count, examples = 0, []
        # Stable source order. Only non-key columns are changed during iteration.
        cursor = c.cursor()
        for i, (r, body, err) in enumerate(c.execute(sql), 1):
            if i % 256 == 0 or op == 'ai':
                progress(i-1, n, 'Modele gönderiliyor' if op=='ai' else 'Kayıtlar işleniyor')
            try:
                x = json.loads(body)
                y = run(x, i, r, err)
                if scoring:
                    if y is x:
                        stats['broken' if err and err.startswith('JSON ·') else 'missing'] += 1
                        continue
                    detail = y[kalite.target_name(p)+'_detay']
                    stats['scored'] += 1
                    stats['rejected'] += int(detail['elendi'])
                    if preview:
                        return dict(examples=[dict(r=r,report=detail,before=sample(x))],
                                    changed=int(encode(y)!=body),partial=True,**stats)
                after = None if y is MISSING else encode(y)
            except Exception as ex:
                raise ValueError(f'Kayıt {r} · {ex}') from ex
            if after == body and not (op == 'edit' and err and err.startswith('JSON ·')):
                continue
            count += 1
            if preview:
                if len(examples) < 3:
                    examples.append(dict(r=r, before=sample(json.loads(body)), after=sample(y)))
                if op == 'ai':
                    break
                continue
            if count == 1:
                cursor.execute('DELETE FROM undo')
            cursor.execute('INSERT INTO undo VALUES(?,?,?)', (r,body,err))
            track(m,wrap(json.loads(body)),-1,err)
            if after is None:
                cursor.execute('DELETE FROM rows WHERE r=?',(r,))
            else:
                new_issue = track(m,wrap(y))
                cursor.execute('UPDATE rows SET body=?,err=? WHERE r=?',(after,new_issue,r))
        if preview:
            return dict(examples=examples, changed=count, partial=op=='ai', **stats)
    if count:
        arrange(m,p)
        finish_meta(c,m)
        put(c,'last',dict(before=saved, changed=count, op=op))
    return dict(changed=count, meta=describe(c), **stats)


PLACEHOLDER = re.compile(r'\{\{\s*([^{}]+?)\s*\}\}')
def render(template, x, i, r, typed=True):
    def value(name):
        if name == '@n':
            return i
        if name == '@row':
            return r
        if name == '@data':
            return x
        v = pick(wrap(x), name)
        if v is MISSING:
            return None
        return v
    if isinstance(template, dict):
        return {k: render(v,x,i,r) for k,v in template.items()}
    if isinstance(template, list):
        return [render(v,x,i,r) for v in template]
    if isinstance(template,str):
        full = PLACEHOLDER.fullmatch(template)
        if full and typed:
            return value(full[1])
        return PLACEHOLDER.sub(lambda match: string(value(match[1])), template)
    return template


def safe_filename(name):
    name = re.sub(r'[^\w .-]', '_', name).strip(' .')[:90]
    return (name or 'veri') + '_' + time.strftime('%Y%m%d_%H%M%S') + '_' + uuid.uuid4().hex[:4]


def export(c, p, m, progress):
    fmt = p['format']
    if fmt not in ('json','jsonl','md','txt','csv','tsv'):
        raise ValueError('Geçersiz çıktı biçimi.')
    sql,n = scope(c,p,m)
    template = p.get('template','')
    structured = fmt in ('json','jsonl')
    if structured and template.strip():
        template = parse(template)
    custom = bool(p.get('template','').strip())
    preview = p.get('preview')
    name = safe_filename(p.get('name') or m['name'].rsplit('.',1)[0])+'.'+fmt
    i = 0
    dest = TMP / (p['job']+'.part')
    csv_fmt = fmt in ('csv','tsv')
    keys = [tokens(col)[0] for col in m['columns']]
    with dest.open('w', encoding='utf-8-sig' if csv_fmt else 'utf-8', newline='') as f:
        if fmt == 'json':
            f.write('[\n')
        if csv_fmt:
            writer = csv.writer(f, delimiter=',' if fmt=='csv' else '\t')
            writer.writerow(keys)
        for i,(r,body,err) in enumerate(c.execute(sql),1):
            if err and err.startswith('JSON ·') and structured:
                raise ValueError(f'{r}. kayıt geçerli JSON değil. Önce düzeltin veya filtreyle hariç tutun.')
            x = json.loads(body)
            data = wrap(x)
            if structured:
                text = encode(render(template,x,i,r)) if custom else body
                f.write((',\n' if i>1 and fmt=='json' else '')+text+('\n' if fmt=='jsonl' else ''))
            elif csv_fmt:
                writer.writerow([string(data.get(k)) for k in keys])
            else:
                if custom:
                    text = render(template,x,i,r,False)
                elif len(data) == 1:
                    text = string(next(iter(data.values())))
                elif fmt == 'md':
                    text = f'## Kayıt {r}\n\n'+'\n\n'.join(f'**{k}** · {string(v)}' for k,v in data.items())
                else:
                    text = '\t'.join(string(v) for v in data.values())
                f.write(text+('\n\n' if fmt=='md' else '\n'))
            if preview and i >= 3:
                break
            if i % 512 == 0:
                progress(i,n,'Dosya yazılıyor')
        if fmt == 'json':
            f.write('\n]\n')
    if preview:
        with dest.open(encoding='utf-8-sig') as f:
            return dict(text=f.read(12000))
    dest.replace(OUT / name)
    return dict(file=name, count=i, path=str(OUT/name), size=(OUT/name).stat().st_size)


def compare(c,p,m,progress):
    other = connect(p['other'])
    b = meta(other)
    key, field = p.get('key',''),p.get('field','')
    def identifier(body, num):
        val = pick(wrap(json.loads(body)),key)
        if blank(val):
            raise ValueError(f'{num}. kayıtta karşılaştırma anahtarı boş.')
        return dump(val)
    def val(body):
        x = json.loads(body)
        return pick(wrap(x),field) if field else x
    def pairs():
        left = c.execute('SELECT r,body FROM rows ORDER BY r')
        right = other.execute('SELECT r,body FROM rows ORDER BY r')
        if not key:
            yield from zip_longest(left,right)
            return
        c.execute('CREATE TEMP TABLE lookup(k TEXT PRIMARY KEY, r INTEGER, used INTEGER DEFAULT 0) WITHOUT ROWID')
        for j,(num,body) in enumerate(right,1):
            try:
                c.execute('INSERT INTO lookup(k,r) VALUES(?,?)',(identifier(body,num),num))
            except Exception as ex:
                if 'UNIQUE' in str(ex):
                    raise ValueError(f'İkinci sette anahtar tekrarlı · kayıt {num}') from ex
                raise
            if j % 512 == 0:
                progress(j,b['count'],'Anahtarlar dizine ekleniyor')
        for num,body in left:
            k = identifier(body,num)
            row = c.execute('SELECT r,used FROM lookup WHERE k=?',(k,)).fetchone()
            if row and row[1]:
                raise ValueError(f'İlk sette anahtar tekrarlı · kayıt {num}')
            if row:
                c.execute('UPDATE lookup SET used=1 WHERE k=?',(k,))
                yield (num,body),other.execute('SELECT r,body FROM rows WHERE r=?',(row[0],)).fetchone()
            else:
                c.execute('INSERT INTO lookup VALUES(?,NULL,1)',(k,))
                yield (num,body),None
        for (num,) in c.execute('SELECT r FROM lookup WHERE used=0 ORDER BY r'):
            yield None, other.execute('SELECT r,body FROM rows WHERE r=?',(num,)).fetchone()
    counts = dict(same=0, changed=0, left=0, right=0)
    diff = []
    name = safe_filename('farklar')+'.jsonl'
    dest = TMP / (p['job']+'.part')
    try:
        with dest.open('w',encoding='utf-8') as f:
            for i,(a,z) in enumerate(pairs(),1):
                av,bv = val(a[1]) if a else MISSING,val(z[1]) if z else MISSING
                if a and z:
                    same = av is bv or (av is not MISSING and bv is not MISSING and
                            json.dumps(av,sort_keys=True)==json.dumps(bv,sort_keys=True))
                    status = 'same' if same else 'changed'
                else:
                    status = 'left' if a else 'right'
                counts[status] += 1
                if status != 'same':
                    row = dict(status=status, a=a[0] if a else None,b=z[0] if z else None)
                    if len(diff)<30:
                        diff.append(dict(**row, before=sample(av)[:1000], after=sample(bv)[:1000]))
                    if av is not MISSING:
                        row['before'] = av
                    if bv is not MISSING:
                        row['after'] = bv
                    f.write(dump(row)+'\n')
                if i % 512 == 0:
                    progress(i,max(m['count'],b['count'],i),'Karşılaştırılıyor')
        dest.replace(OUT / name)
        return dict(counts=counts, diff=diff, file=name)
    finally:
        other.close()
