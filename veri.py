"""Doku • Dosya okuma, alan yolları ve çalışma kopyaları."""
import csv
import json
import os
from pathlib import Path
import re
import sqlite3
import time

BASE = Path(__file__).resolve().parent
HOME = Path(os.environ.get('DOKU_HOME', BASE / 'calisma')).resolve()
DB = HOME / 'veriler'
OUT = HOME / 'ciktilar'
TMP = HOME / 'gecici'
for directory in (DB, OUT, TMP):
    directory.mkdir(exist_ok=True, parents=True)
LIMIT = 8 * 1024 * 1024
FORMATS = ('json', 'jsonl', 'ndjson', 'txt', 'md', 'markdown', 'csv', 'tsv')
MISSING = object()


def dump(x):
    return json.dumps(x, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def invalid_constant(value):
    raise ValueError(f'Geçersiz JSON değeri: {value}')


def unique_object(pairs):
    d = dict(pairs)
    if len(d) != len(pairs):
        raise ValueError('Aynı nesnede tekrarlanan alan adı')
    return d


def parse(s):
    return json.loads(s, parse_constant=invalid_constant, object_pairs_hook=unique_object)


def db_path(uid):
    if not re.fullmatch('[0-9a-f]{16}', str(uid)):
        raise ValueError('Veri seti kimliği geçersiz.')
    return DB / (uid + '.sqlite')


def connect(uid, new=False):
    path = db_path(uid)
    if not new and not path.is_file():
        raise ValueError('Veri seti bulunamadı.')
    c = sqlite3.connect(path, timeout=8)
    c.executescript('PRAGMA temp_store=FILE; PRAGMA cache_size=-12288; PRAGMA synchronous=NORMAL;')
    if new:
        c.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE rows (r INTEGER PRIMARY KEY, body TEXT NOT NULL, err TEXT);
            CREATE TABLE info (k TEXT PRIMARY KEY, v TEXT);
            CREATE TABLE undo (r INTEGER PRIMARY KEY, body TEXT, err TEXT);
            CREATE TABLE hits (pos INTEGER PRIMARY KEY, r INTEGER UNIQUE);
        """)
    return c


def put(c, k, x):
    c.execute('INSERT OR REPLACE INTO info VALUES(?,?)', (k, dump(x)))


def get(c, k, default=None):
    r = c.execute('SELECT v FROM info WHERE k=?', (k,)).fetchone()
    return json.loads(r[0]) if r else default


def meta(c):
    m = get(c, 'meta')
    if not m:
        raise ValueError('Veri henüz hazır değil.')
    return m


def describe(c):
    last = get(c, 'last')
    if last:
        last.pop('before', None)
    return {**meta(c), 'undo': last, 'filter': get(c, 'filter'), 'eleme': get(c,'eleme')}


def string(x):
    return '' if x is None or x is MISSING else x if isinstance(x, str) else dump(x)


def blank(x):
    return x is MISSING or x is None or x == [] or x == {} or isinstance(x, str) and not x.strip()


def wrap(x):
    return x if isinstance(x, dict) else {'$': x}


def unpack(x, root):
    return x['$'] if root and list(x) == ['$'] else x


# Key paths support literal dots, brackets, and backslashes via backslash escapes.
ESC = re.compile(r'([\\.\[\]])')
def escape(k):
    return ESC.sub(r'\\\1', k) if k else r'\e'


def tokens(path):
    if not path:
        return []
    parts = []
    buf = ''
    i = 0
    while i < len(path):
        ch = path[i]
        if ch == '\\' and i+1 < len(path):
            i += 1
            if path[i] == 'e' and not buf:
                parts.append('')
            else:
                buf += path[i]
        elif ch in '.[':
            if buf:
                parts.append(buf)
                buf = ''
            if ch == '[':
                end = path.find(']', i)
                if end == -1 or not (path[i+1:end].isdigit() or i+1 == end):
                    raise ValueError('Dizi için [] veya [0] biçimini kullanın.')
                parts.append(None if end == i+1 else int(path[i+1:end]))
                i = end
        else:
            buf += ch
        i += 1
    if buf:
        parts.append(buf)
    if not parts:
        raise ValueError('Geçersiz alan yolu.')
    return parts


def refs(x, parts, create=False):
    """Yield (container, key, value). [] matches every element."""
    if not parts:
        return
    key = parts[0]
    if key is None:
        if isinstance(x, list):
            for i, v in enumerate(x):
                if len(parts) == 1:
                    yield x, i, v
                else:
                    yield from refs(v, parts[1:], create)
        return
    if isinstance(x, dict) and isinstance(key, str):
        if key not in x:
            if not create:
                return
            if len(parts) == 1:
                yield x, key, MISSING
                return
            if not isinstance(parts[1], str):
                return
            x[key] = {}
    elif not (isinstance(x, list) and isinstance(key, int) and key < len(x)):
        return
    if len(parts) == 1:
        yield x, key, x[key]
    else:
        yield from refs(x[key], parts[1:], create)


def pick(x, path, default=MISSING):
    parts = tokens(path)
    values = [v for _, _, v in refs(x, parts)]
    if not values:
        return default
    return values if None in parts else values[0]


def leaves(x):
    if isinstance(x, (dict, list)):
        for k, v in (x.items() if isinstance(x, dict) else enumerate(x)):
            if isinstance(v, (dict, list)):
                yield from leaves(v)
            else:
                yield x, k, v


PAIRS = {'(': ')', '[': ']', '{': '}', '“': '”', '«': '»', '‘': '’'}
BRACKETS = re.compile(r'[()\[\]{}"“”«»‘’]|(?<!\w)\'|\'(?!\w)')
def check_text(s):
    stack = []
    quotes = {}
    for match in BRACKETS.finditer(s):
        a, i = match[0], match.start()
        if i and s[i-1] == '\\':
            continue
        if a in ('"', "'"):
            if a in quotes:
                del quotes[a]
            else:
                quotes[a] = i
        elif a in PAIRS:
            if len(stack) > 4096:
                return 'Çok derin parantez dizisi'
            stack.append((a, i))
        elif stack and a == PAIRS[stack[-1][0]]:
            stack.pop()
        elif a != '’' or i == 0 or not s[i-1].isalnum():
            return f'Fazladan {a} · karakter {i+1}'
    if stack:
        a, i = stack[-1]
        return f'Kapanmamış {a} · karakter {i+1}'
    if quotes:
        return f'Kapanmamış tırnak · karakter {next(iter(quotes.values()))+1}'


def inspect_fields(x, path='', depth=0):
    if depth > 80:
        raise ValueError('En fazla 80 iç içe düzey destekleniyor.')
    if path:
        yield path, x
    if isinstance(x, dict):
        for k, v in x.items():
            yield from inspect_fields(v, (path + '.' if path else '') + escape(k), depth+1)
    elif isinstance(x, list):
        for v in x:
            yield from inspect_fields(v, path+'[]', depth+1)


def raw_issue(x):
    """Ön elemede, içe aktarımda elenen adayların gerekçelerini de göster."""
    for path,v in inspect_fields(x):
        if isinstance(v,str) and (problem := check_text(v)):
            return path+' · '+problem


def contextual_issue(x,err):
    if not err or err.startswith('JSON ·'):
        return err
    # Metin kurallarını yalnızca ilk tarama bir aday bulduğunda yükle.
    import bicim
    status,reason,*_ = bicim.kontrol(x,*bicim.pair(x),err)
    return None if status=='gecti' else reason


def refresh_issues(c,m):
    """Eski kopyaların yalnızca kayıtlı biçim uyarılarını yeniden değerlendir."""
    if m.get('context_checked'):
        return
    for r,body,err in c.execute('SELECT r,body,err FROM rows WHERE err IS NOT NULL'):
        if err.startswith('JSON ·'):
            continue
        issue=contextual_issue(wrap(json.loads(body)),err)
        if issue!=err:
            c.execute('UPDATE rows SET err=? WHERE r=?',(issue,r))
    m['issues']=c.execute('SELECT COUNT(err) FROM rows').fetchone()[0]
    m['context_checked']=True
    put(c,'meta',m)
    if any(rule.get('op')=='issues' for rule in (get(c,'filter') or {}).get('rules',[])):
        c.execute('DELETE FROM hits')
        c.execute("DELETE FROM info WHERE k='filter'")


def track(m, x, sign=1, err=None):
    fields = m['fields']
    m['count'] += sign
    seen = set()
    for path, v in inspect_fields(x):
        if path not in fields:
            if len(fields) >= 4096 or len(path) > 1024:
                raise ValueError('Çok fazla farklı alan veya çok uzun alan adı (4.096 yol, 1.024 karakter).')
            fields[path] = [0, 0, 0]
        counts = fields[path]
        counts[0] += sign
        if path not in seen:
            counts[1] += sign
            seen.add(path)
        if not blank(v):
            counts[2] += sign
        if sign>0 and not err and isinstance(v, str):
            problem = check_text(v)
            if problem:
                err = path + ' · ' + problem
    if sign>0 and err:
        err = contextual_issue(x,err)
    if err:
        m['issues'] += sign
        if err.startswith('JSON ·'):
            m['broken'] += sign
    return err


def finish_meta(c, m):
    m['fields'] = {k: v for k, v in m['fields'].items() if v[0]}
    m['columns'] = [k for k in m['fields'] if len(tokens(k)) == 1]
    m['max'] = c.execute('SELECT coalesce(max(r),0) FROM rows').fetchone()[0]
    m['rev'] = m.get('rev', 0)+1
    m['updated'] = time.time()
    put(c, 'meta', m)
    c.execute('DELETE FROM hits')
    c.execute("DELETE FROM info WHERE k IN ('filter','eleme')")
    c.execute('DROP TABLE IF EXISTS eleme')


def json_records(f):
    # Decode one array member at a time. Reject incomplete documents with an offset.
    decoder = json.JSONDecoder(parse_constant=invalid_constant, object_pairs_hook=unique_object)
    buf, pos, base, eof = '', 0, 0, False
    def more():
        nonlocal buf, pos, base, eof
        chunk = f.read(256 * 1024)
        base += pos
        buf, pos, eof = buf[pos:] + chunk, 0, not chunk
    def skip():
        nonlocal pos
        while True:
            while pos < len(buf) and buf[pos] in ' \t\r\n':
                pos += 1
            if pos < len(buf) or eof:
                return buf[pos:pos+1]
            more()
    array = skip() == '['
    if array:
        pos += 1
    n = 0
    if array and skip() == ']':
        pos += 1
    else:
        while True:
            skip()
            while True:
                try:
                    v, end = decoder.raw_decode(buf, pos)
                    if end-pos > LIMIT:
                        raise ValueError(f'{n+1}. JSON kaydı 8 milyon karakteri aşıyor.')
                    if not eof and (end == len(buf) or buf[end] in '.Ee+-0123456789'):
                        if len(buf)-pos > LIMIT:
                            raise ValueError('JSON kaydı çok büyük veya sayı geçersiz.')
                        more()
                        continue
                    pos = end
                    break
                except json.JSONDecodeError as ex:
                    if eof or len(buf)-pos > LIMIT:
                        raise ValueError(f'JSON · kayıt {n+1}, karakter {base+ex.pos+1}: {ex.msg}. '
                                         'Parantez ve tırnakları kontrol edin. Kayıt sınırı 8 milyon karakter.') from ex
                    more()
            n += 1
            yield v, None
            if not array:
                break
            ch = skip()
            if ch == ']':
                pos += 1
                break
            if ch != ',':
                raise ValueError(f'JSON · karakter {base+pos+1}: virgül veya ] bekleniyor.')
            pos += 1
    if skip():
        raise ValueError(f'JSON sonrasında fazla veri · karakter {base+pos+1}. JSONL biçimini deneyin.')


def lines(f):
    while True:
        s = f.readline(LIMIT+1)
        if not s:
            break
        if len(s) > LIMIT:
            raise ValueError('Bir satır 8 milyon karakteri geçti. Dosya biçimini kontrol edin.')
        yield s


def records(f, fmt, mode):
    if fmt == 'json':
        yield from json_records(f)
    elif fmt in ('csv', 'tsv'):
        csv.field_size_limit(LIMIT)
        reader = csv.reader(lines(f), delimiter=',' if fmt == 'csv' else '\t', strict=True)
        header = next(reader, [])
        if len(set(header)) != len(header) or not all(header):
            raise ValueError('Başlıklar dolu ve benzersiz olmalı.')
        for row in reader:
            if len(row) != len(header):
                raise ValueError(f'Sütun sayısı farklı · satır {reader.line_num}.')
            yield dict(zip(header, row)), None
    elif fmt in ('jsonl', 'ndjson'):
        for number, line in enumerate(lines(f), 1):
            if not line.strip():
                continue
            try:
                value = parse(line)
            except ValueError as ex:
                yield {'_raw': line.rstrip('\r\n')}, f'JSON · satır {number} · {str(ex)[:240]}'
            else:
                yield value, None
    elif fmt in ('txt', 'md', 'markdown'):
        block = []
        length = 0
        for s in lines(f):
            if mode == 'line':
                yield {'text': s.rstrip('\r\n')}, None
                continue
            if mode == 'paragraph' and not s.strip() or mode == 'heading' and re.match(r'^#{1,6}\s+', s):
                if block:
                    yield {'text': ''.join(block).rstrip('\r\n')}, None
                    block, length = [], 0
                if mode == 'paragraph':
                    continue
            length += len(s)
            if length > LIMIT:
                raise ValueError('Metin bölümü 8 milyon karakteri geçti. Satır olarak açmayı deneyin.')
            block.append(s)
        if block:
            yield {'text': ''.join(block).rstrip('\r\n')}, None
    else:
        raise ValueError('Dosya biçimi desteklenmiyor.')


def encode(x):
    s = dump(x)
    if len(s) > LIMIT:
        raise ValueError('Tek kayıt 8 milyon karakteri geçemez.')
    return s


def ingest(p, progress):
    source = Path(p['source'])
    size = source.stat().st_size
    fmt = p['format']
    c = connect(p['id'], True)
    m = dict(id=p['id'], name=p['name'], format=fmt, size=size, fields={}, count=0,
             issues=0, broken=0, context_checked=True, demo=p.get('demo', False))
    encoding = p.get('encoding', 'utf-8-sig')
    if encoding not in ('utf-8-sig', 'utf-16', 'cp1254', 'iso8859-9'):
        raise ValueError('Desteklenmeyen kodlama.')
    try:
        with c, open(source, encoding=encoding, newline='' if fmt in ('csv','tsv') else None) as f:
            cursor = c.cursor()
            for n, (value, err) in enumerate(records(f, fmt, p.get('mode','line')), 1):
                x = wrap(value)
                issue = track(m, x, err=err)
                cursor.execute('INSERT INTO rows VALUES(?,?,?)', (n, encode(value), issue))
                if n % 512 == 0 or n < 10:
                    progress(n, 0, 'Dosya okunuyor', min(99, int(f.buffer.tell()*100/max(1, size))))
            finish_meta(c, m)
        return describe(c)
    except UnicodeDecodeError as ex:
        raise ValueError('Metin kodlaması uyuşmadı. UTF-8, Windows-1254 veya UTF-16 deneyin.') from ex
    finally:
        c.close()


def view_row(r, s, err, visible=None, limit=600):
    value = json.loads(s)
    sample, cut = {}, []
    budget = 65536
    for k, v in wrap(value).items():
        if visible is not None and k not in visible:
            continue
        length = len(string(v))
        if length > min(limit, budget):
            sample[k] = string(v)[:max(0, min(limit, budget))] + '…'
            cut.append(k)
        else:
            sample[k] = str(v) if type(v) is int and abs(v)>9007199254740991 else v
        budget -= min(length, limit)
        if budget <= 0 or len(sample) >= 150:
            break
    return dict(r=r, data=sample, err=err, cut=cut, raw=s if len(s) <= 2500 else s[:2500]+'…')


def page(c, p):
    m = meta(c)
    flt = get(c, 'filter')
    n = flt['count'] if flt else m['count']
    size = max(1, min(100, int(p.get('size', 50))))
    start = max(0, min(int(p.get('start', 0)), max(0, (n-1)//size*size)))
    if flt:
        q = 'SELECT rows.* FROM hits JOIN rows USING(r) WHERE pos>? ORDER BY pos LIMIT ?'
        args = (start,size)
    elif m['max'] == n:
        q = 'SELECT * FROM rows WHERE r>? ORDER BY r LIMIT ?'
        args = (start,size)
    else:
        q = 'SELECT * FROM rows ORDER BY r LIMIT ? OFFSET ?'
        args = (size,start)
    visible = set(p['visible']) if 'visible' in p else None
    rows = [view_row(*row,visible) for row in c.execute(q, args)]
    report = get(c,'eleme')
    if report and rows:
        ids = [row['r'] for row in rows]
        params = ','.join('?' for _ in ids)
        states = dict(c.execute('SELECT r,state FROM eleme WHERE r IN ('+params+')',ids))
        for row in rows:
            row['state'] = states.get(row['r'])
    return dict(total=n, start=start, rows=rows, rev=m['rev'], reportId=report and report['id'])


def scope(c, p, m):
    which = p.get('scope', 'all')
    if which == 'selected':
        ids = set(map(int, p.get('ids', [])))
        if not ids or len(ids) > 10000:
            raise ValueError('1–10.000 kayıt seçin. Daha geniş kapsam için filtre kullanın.')
        c.execute('CREATE TEMP TABLE IF NOT EXISTS sel (r INTEGER PRIMARY KEY)')
        c.execute('DELETE FROM sel')
        c.executemany('INSERT INTO sel VALUES(?)', ((i,) for i in ids))
        return 'SELECT rows.* FROM sel CROSS JOIN rows USING(r) ORDER BY sel.r', len(ids)
    if which == 'filter':
        flt = get(c, 'filter')
        if not flt or p.get('filterId') != flt['id']:
            raise ValueError('Filtre değişti. Görünümü yenileyin.')
        return 'SELECT rows.* FROM hits CROSS JOIN rows USING(r) ORDER BY pos', flt['count']
    if which == 'all':
        return 'SELECT * FROM rows ORDER BY r', m['count']
    raise ValueError('Geçersiz kapsam.')
