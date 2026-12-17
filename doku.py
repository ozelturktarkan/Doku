"""Doku yerel HTTP sunucusu. python -X utf8 doku.py --open"""
import argparse
import contextlib
import http.client
import http.server
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import threading
import time
from urllib.parse import unquote, urlsplit
import webbrowser

import islem
import kalite
import model
import on_eleme
import inceleme
from veri import (BASE, DB, OUT, TMP, FORMATS, LIMIT, connect, db_path, describe, dump,
                  get, ingest, meta, page)

WEB = BASE / 'web'
TOKEN = secrets.token_urlsafe(24)
PORT = 8787
LOCK = threading.RLock()
ACTIVE = None
JOBS = {}
OPS = {'filter':islem.search, 'mutate':islem.mutate,'frequency':islem.frequency,
       'screen':on_eleme.scan,'screen_filter':on_eleme.use_report,'screen_export':on_eleme.use_report,
       'review_export':inceleme.export,'review_model':inceleme.advise,'review_close':inceleme.close_one,
       'export':islem.export,'compare':islem.compare,'ask':model.ask}


def work(p, progress):
    if p['action'] == 'import':
        return ingest(p, progress)
    if p['action'] == 'models':
        return dict(models=model.endpoint(p))
    with contextlib.closing(connect(p['id'])) as c, c:
        c.execute('BEGIN IMMEDIATE')
        m = meta(c)
        if p.get('rev') != m['rev']:
            raise ValueError('Veri değişti. Sayfayı yenileyip tekrar deneyin.')
        return OPS[p['action']](c, p, m, progress)


def worker():
    last = 0
    def report(done, total, label, pct=None):
        nonlocal last
        now = time.monotonic()
        if now-last > 0.22:
            print(dump(dict(done=done,total=total,label=label,pct=pct)), flush=True)
            last = now
    try:
        p = json.loads(sys.stdin.buffer.read())
        result = work(p,report)
        print(dump({'result':result}),flush=True)
    except Exception as ex:
        print(dump({'error':str(ex)[:1600] or type(ex).__name__}),flush=True)


def remove_db(uid):
    path = db_path(uid)
    for suffix in ('','-wal','-shm'):
        Path(str(path)+suffix).unlink(missing_ok=True)


def dispatch(p):
    global ACTIVE
    job = p['job']
    state = JOBS[job]
    final = {}
    try:
        child = subprocess.Popen([sys.executable,'-X','utf8',str(BASE / 'doku.py'),'--worker'],
                                 stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                 creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        with LOCK:
            state['child'] = child
            if state.get('cancel'):
                child.kill()
        with child:
            child.stdin.write(dump(p).encode())
            child.stdin.close()
            for line in child.stdout:
                data = json.loads(line)
                if 'result' in data or 'error' in data:
                    final = data
                else:
                    state['progress'] = data
        if not final:
            final = {'error':'İşlem durduruldu.' if state.get('cancel') else 'İşlem beklenmedik biçimde sonlandı.'}
    except Exception as ex:
        final = {'error':'İşlem durduruldu.' if state.get('cancel') else str(ex)}
    finally:
        try:
            if p['action'] == 'import':
                if p.get('upload'):
                    Path(p['source']).unlink(missing_ok=True)
                if 'error' in final:
                    remove_db(p['id'])
            (TMP / (job+'.part')).unlink(missing_ok=True)
        except OSError:
            pass
        with LOCK:
            state.pop('child',None)
            state.update(final)
            state['finished'] = True
            ACTIVE = None


def schedule(p):
    global ACTIVE
    with LOCK:
        if ACTIVE:
            raise ValueError('Bir işlem çalışıyor. Bitmesini bekleyin veya iptal edin.')
        if p['action']=='import':
            source = Path(str(p.get('source','')).strip().strip('"'))
            if p.get('upload'):
                uid = p['upload']
                if not re.fullmatch('[a-f0-9]{24}',uid):
                    raise ValueError('Yükleme kimliği hatalı.')
                source = TMP / (uid+'.upload')
            else:
                p['name'] = source.name
                if source.suffix.lower().lstrip('.') not in FORMATS or not source.is_absolute() or str(source).startswith('\\\\'):
                    raise ValueError('Desteklenen bir dosyanın tam yerel yolunu girin.')
            if not source.is_file():
                raise ValueError('Dosya bulunamadı. Yolu kontrol edin.')
            p.update(id=secrets.token_hex(8),source=str(source),demo=False)
        elif p['action'] not in (*OPS,'models'):
            raise ValueError('Bilinmeyen işlem.')
        job = secrets.token_hex(12)
        while len(JOBS)>=6:
            JOBS.pop(next(iter(JOBS)))
        JOBS[job] = dict(action=p['action'],id=p.get('id'),finished=False)
        ACTIVE = job
        p['job'] = job
        threading.Thread(target=dispatch,args=(p,),daemon=True).start()
        return {'job': job}


def catalog():
    files = []
    for path in DB.glob('*.sqlite'):
        try:
            with contextlib.closing(connect(path.stem)) as c:
                m = get(c,'meta')
                if m:
                    files.append({k:m[k] for k in ('id','name','count','format','updated','demo')})
        except Exception:
            continue
    return dict(files=sorted(files,key=lambda m:-m['updated']), active=ACTIVE, out=str(OUT), rubric=kalite.RUBRIC,
                version=on_eleme.VERSION, checks=on_eleme.TOOLS, states=on_eleme.LABELS)


def api(p):
    cmd = p['cmd']
    if cmd=='list':
        return catalog()
    if cmd in ('status','cancel'):
        with LOCK:
            s = JOBS.get(p['job'])
            if not s:
                raise ValueError('İşlem artık mevcut değil. Görünümü yenileyin.')
            if cmd=='cancel' and not s['finished']:
                s['cancel'] = True
                if s.get('child'):
                    s['child'].kill()
            return {k:v for k,v in s.items() if k!='child'}
    if cmd=='start':
        return schedule(p)
    if cmd=='forget':
        with LOCK:
            if ACTIVE:
                raise ValueError('Devam eden işlem var.')
            remove_db(p['id'])
        return {}
    if cmd in ('meta','page','row'):
        with contextlib.closing(connect(p['id'])) as c:
            c.execute('BEGIN')
            if cmd=='meta':
                return describe(c)
            if cmd=='page':
                return page(c,p)
            row = c.execute('SELECT * FROM rows WHERE r=?',(int(p['r']),)).fetchone()
            if not row:
                raise ValueError('Kayıt bulunamadı.')
            result = dict(r=row[0],body=row[1],err=row[2])
            if p.get('reportId'):
                if (get(c,'eleme') or {}).get('id')!=p['reportId']:
                    raise ValueError('Ön eleme sonuçları değişti. Görünümü yenileyin.')
                detail = c.execute('SELECT report FROM eleme WHERE r=?',(row[0],)).fetchone()
                if detail:
                    result['eleme'] = json.loads(detail[0])
            return result
    raise ValueError('Bilinmeyen istek.')


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def check(self,post=False):
        hosts = ['127.0.0.1:'+str(self.server.server_port),'localhost:'+str(self.server.server_port)]
        host = self.headers.get('Host','')
        if host not in hosts or self.headers.get('Origin','http://'+host) != 'http://'+host:
            raise ValueError('Yalnızca yerel erişim.')
        if post and self.headers.get('X-Doku') != TOKEN:
            raise ValueError('Oturum değişti. Sayfayı yenileyin.')

    def headers_for(self,kind,length,status=200):
        self.send_response(status)
        self.send_header('Content-Type',kind)
        self.send_header('Content-Length',str(length))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()

    def data(self,obj,status=200):
        raw = dump(obj).encode()
        self.headers_for('application/json; charset=utf-8',len(raw),status)
        self.wfile.write(raw)

    def do_GET(self):
        try:
            self.check()
            path = unquote(urlsplit(self.path).path)
            if path.startswith('/download/'):
                name = path[10:]
                if not re.fullmatch(r'[\w .-]+_\d{8}_\d{6}_[a-f0-9]{4}\.(jsonl?|txt|md|csv|tsv)',name):
                    raise ValueError('Hatalı dosya adı.')
                target = OUT / name
                with target.open('rb') as f:
                    self.headers_for('application/octet-stream',target.stat().st_size)
                    while block:=f.read(512*1024):
                        self.wfile.write(block)
                return
            if path not in ('/','/style.css','/app.js','/icons.js','/logo.svg'):
                self.send_error(404)
                return
            name = path[1:] or 'index.html'
            content = (WEB / name).read_bytes().replace(b'__DOKU_TOKEN__',TOKEN.encode())
            kind = {'js':'text/javascript','css':'text/css','html':'text/html','svg':'image/svg+xml'}[name.split('.')[-1]]
            self.headers_for(kind+'; charset=utf-8',len(content))
            self.wfile.write(content)
        except (ConnectionResetError,BrokenPipeError,ConnectionAbortedError):
            pass
        except Exception as ex:
            self.data({'error':str(ex)},400)

    def do_POST(self):
        try:
            self.check(True)
            n = int(self.headers.get('Content-Length','-1'))
            if self.path=='/upload' and n>=0:
                uid = secrets.token_hex(12)
                path = TMP / (uid+'.upload')
                try:
                    with path.open('xb') as f:
                        while n:
                            chunk = self.rfile.read(min(n,512*1024))
                            if not chunk:
                                raise ValueError('Eksik yükleme.')
                            f.write(chunk)
                            n -= len(chunk)
                except Exception:
                    path.unlink(missing_ok=True)
                    raise
                self.data(dict(upload=uid))
            elif self.path=='/api' and 0<n<=LIMIT*5:
                request = json.loads(self.rfile.read(n))
                if request.get('cmd')=='stop':
                    with LOCK:
                        if ACTIVE:
                            raise ValueError('Devam eden işlem var. Önce tamamlayın veya iptal edin.')
                        self.data({'ok':True})
                        self.server.shutdown()
                else:
                    self.data(api(request))
            else:
                raise ValueError('İstek geçersiz veya çok büyük.')
        except (ConnectionResetError,BrokenPipeError,ConnectionAbortedError):
            pass
        except Exception as ex:
            self.data(dict(error=str(ex)),400)


def screen_file(source, checks=None, review=False):
    """Otomasyon için geçici çalışma kopyasında tarayıcısız ön eleme."""
    source = Path(source).resolve()
    fmt = source.suffix.lower().lstrip('.')
    if fmt not in FORMATS or not source.is_file():
        raise ValueError('Desteklenen bir veri dosyası seçin.')
    uid, job = secrets.token_hex(8), secrets.token_hex(12)
    def silent(*args):
        pass
    try:
        m = ingest(dict(id=uid, source=source, name=source.name, format=fmt),silent)
        base = dict(id=uid,rev=m['rev'],job=job)
        summary = work(dict(base,action='screen',checks=checks or list(on_eleme.TOOLS)),silent)
        report = work(dict(base,action='screen_export',reportId=summary['id']),silent)
        result = dict(summary=summary,report=report['path'])
        if review:
            result['review'] = work(dict(base,action='review_export',reportId=summary['id']),silent)
        return result
    finally:
        remove_db(uid)
        (TMP / (job+'.part')).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=PORT)
    parser.add_argument('--open',action='store_true')
    parser.add_argument('--stop',action='store_true')
    parser.add_argument('--on-eleme',type=Path,metavar='DOSYA',help='Model kullanmadan JSONL raporu üret ve çık.')
    parser.add_argument('--inceleme-paketi',action='store_true',help='Uyarılı kayıtları ve karşılaştırmaları ayrı JSONL dosyasına yaz.')
    parser.add_argument('--version',action='version',version='Doku v'+on_eleme.VERSION)
    parser.add_argument('--kontrol',nargs='+',choices=list(on_eleme.TOOLS),help='Ön elemede kullanılacak araçlar.')
    args = parser.parse_args()
    if args.on_eleme:
        try:
            print(dump(screen_file(args.on_eleme,args.kontrol,args.inceleme_paketi)))
        except (ValueError,OSError) as e:
            parser.error(str(e))
        return
    if args.kontrol or args.inceleme_paketi:
        parser.error('Tarama seçenekleri için --on-eleme DOSYA kullanın.')
    url = f'http://127.0.0.1:{args.port}/'
    if args.stop:
        client = http.client.HTTPConnection('127.0.0.1',args.port,timeout=4)
        try:
            client.request('GET','/')
            match = re.search(rb'<meta name="doku" content="([a-zA-Z0-9_-]+)">',client.getresponse().read(8192))
            if not match:
                raise SystemExit('Bu portta Doku bulunamadı.')
            client.request('POST','/api',b'{"cmd":"stop"}',{'X-Doku':match[1].decode()})
            response = json.loads(client.getresponse().read())
            if not response.get('ok'):
                raise SystemExit(response.get('error','Durdurulamadı.'))
            print('Doku durduruldu.')
        except ConnectionRefusedError:
            print('Doku zaten kapalı.')
        finally:
            client.close()
        return
    try:
        httpd = http.server.ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    except OSError:
        if args.open:
            client = http.client.HTTPConnection('127.0.0.1',args.port,timeout=3)
            try:
                client.request('GET','/')
                if b'<meta name="doku"' in client.getresponse().read(4096):
                    webbrowser.open(url)
                    return
            except (OSError,http.client.HTTPException):
                pass
            finally:
                client.close()
        print('Bağlantı noktası kullanımda. Doku zaten açıksa '+url+' adresine gidin.')
        raise
    for f in TMP.glob('*'):
        if f.suffix in ('.part','.upload') and f.stat().st_mtime<time.time()-86400:
            f.unlink(missing_ok=True)
    if not catalog()['files']:
        ingest(dict(id=secrets.token_hex(8),demo=True,source=BASE / 'ornek.jsonl',
                    name='sohbet_ornekleri.jsonl',format='jsonl'),lambda *a:None)
    print('Doku çalışıyor  '+url+'   •   Durdurmak için Ctrl+C',flush=True)
    if args.open:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        with LOCK:
            if ACTIVE and JOBS[ACTIVE].get('child'):
                JOBS[ACTIVE]['child'].kill()
        httpd.server_close()


if __name__=='__main__':
    if '--worker' in sys.argv:
        worker()
    else:
        main()
