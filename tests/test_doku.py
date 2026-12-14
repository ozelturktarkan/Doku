import contextlib
import http.client
import http.server
import io
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
import threading
import time
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
folder = tempfile.TemporaryDirectory()
os.environ['DOKU_HOME']=folder.name

import doku
import veri
import model


class FakeModel(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send(self,obj):
        raw=veri.dump(obj).encode()
        self.send_response(200)
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
    def do_GET(self):
        self.send({'/v1/models':dict(data=[dict(id='test')]),'/api/tags':dict(models=[dict(name='test')]),
                   '/api/v1/model':dict(result='test')}[self.path])
    def do_POST(self):
        req=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path=='/api/v1/generate':
            self.send(dict(results=[dict(text='Deneme')]))
            return
        msg=req['messages']
        if msg[-1]['role']=='tool':
            reply=dict(role='assistant',content=msg[-1]['content'])
        elif 'tools' in req:
            fn=dict(name='alan_say',arguments='{"alan":"a"}')
            reply=dict(role='assistant',content='',tool_calls=[dict(id='test_1',type='function',function=fn)])
        else:
            reply=dict(role='assistant',content=veri.dump(dict(value=93 if '100' in msg[0]['content'] else 'Selam')))
        self.send(dict(message=reply) if self.path=='/api/chat' else dict(choices=[dict(message=reply)]))


class Tests(unittest.TestCase):
    def add(self, text, fmt='jsonl', **opts):
        uid=secrets.token_hex(8)
        src=Path(folder.name)/(uid+'.'+fmt)
        src.write_text(text,encoding='utf8')
        return doku.work(dict(id=uid,source=str(src),name=src.name,format=fmt,action='import',**opts),lambda *a:None)

    def op(self,m,action='mutate',**p):
        return doku.work(dict(id=m['id'],rev=m['rev'],job=secrets.token_hex(12),action=action,**p),lambda *a:None)

    def row(self,m,n=1):
        return json.loads(doku.api(dict(cmd='row',id=m['id'],r=n))['body'])

    def test_boundary(self):
        s='["'+'a'*(262144-7)+'",12345.25,{"a":"x,y"},false,null]'
        self.assertEqual([x for x,e in veri.json_records(io.StringIO(s))],json.loads(s))
        for broken in ('[1,2', '[1,]', '{"x":1} []', '["x]', '[{"x":1,"x":2}]'):
            with self.assertRaises(ValueError):
                list(veri.json_records(io.StringIO(broken)))

    def test_broken(self):
        m=self.add('{"a":(}\n{"a":"mavi ("}\n{"b":"a\\""}\n{"c":1,"c":2}')
        self.assertEqual((m['count'],m['broken'],m['issues']),(4,2,4))
        with self.assertRaises(ValueError):
            self.op(m,'export',format='json')
        m=self.op(m,op='edit',scope='selected',ids=[1],body='{"a":1}')['meta']
        self.assertEqual((m['broken'],m['issues']),(1,3))
        self.assertEqual(self.row(m),{'a':1})
        m=self.op(m,op='undo')['meta']
        self.assertIn('_raw',self.row(m))

    def test_nested(self):
        m=self.add('[{"messages":[{"content":"Merhaba"},{"content":"123"}],"a.b":4},'
                   '{"messages":[{"content":""}]}]','json')
        self.assertEqual(m['fields']['messages[].content'],[3,2,2])
        self.assertEqual(veri.pick(self.row(m),r'a\.b'),4)
        m=self.op(m,'filter',rules=[dict(field='messages[].content',term='^mer',regex=True),
                                    dict(field=r'a\.b',op='gte',term=4)])
        self.assertEqual(m['filter']['count'],1)
        p=dict(op='replace',scope='filter',filterId=m['filter']['id'],field='messages[0].content',
               regex=True,term='(mer)haba',replacement=r'\1!')
        self.assertEqual(self.op(m,**p,preview=True)['changed'],1)
        m=self.op(m,**p)['meta']
        self.assertEqual(veri.pick(self.row(m),'messages[0].content'),'Mer!')
        m=self.op(m,op='fill',field='messages[].content',value='dolu')['meta']
        self.assertEqual(veri.pick(self.row(m,2),'messages[0].content'),'dolu')
        m=self.op(m,op='drop',field='messages[].content')['meta']
        self.assertNotIn('messages[].content',m['fields'])

    def test_scope(self):
        m=self.add('a\nb\nc\nd\ne','txt')
        m=self.op(m,op='number',scope='selected',ids=[5,2,4],field='id',prefix='TR',step=2,start=1,pad=3)['meta']
        self.assertEqual(self.row(m,4)['id'],'TR003')
        m=self.op(m,op='move',field='id',target='text')['meta']
        self.assertEqual(list(self.row(m,2)),['id','text'])
        m=self.op(m,op='rename',field='id',target='key')['meta']
        self.assertEqual(m['columns'],['key','text'])
        stats=self.op(m,'frequency',field='key')
        self.assertEqual((stats['missing'],stats['distinct']),(2,3))
        m=self.op(m,op='delete',scope='selected',ids=[2,3,4])['meta']
        self.assertEqual(m['count'],2)
        self.assertEqual(doku.api(dict(cmd='page',id=m['id'],size=1,start=1))['rows'][0]['r'],5)
        m=self.op(m,op='undo')['meta']
        self.assertEqual(m['count'],5)
        m=self.op(m,op='add',body='{"a":2}')['meta']
        self.assertEqual(self.row(m,6),{'a':2})
        self.assertEqual(self.op(m,op='undo')['meta']['count'],5)

    def test_atomic(self):
        m=self.add('{"a":2}\n{"a":1,"b":2}')
        with self.assertRaises(ValueError):
            self.op(m,op='rename',field='a',target='b')
        self.assertEqual(self.row(m),{'a':2})
        self.op(m,op='drop',field='b')
        with self.assertRaises(ValueError):
            self.op(m,op='drop',field='a')

    def test_export(self):
        m=self.add('# A\na\n\n# B\nb','md',mode='heading')
        t='{"id":"{{@n}}","messages":[{"content":"{{text}}"}]}'
        for kind in ('jsonl','json'):
            out=self.op(m,'export',format=kind,template=t)
            z=self.add(Path(out['path']).read_text(encoding='utf8'),kind)
            self.assertEqual(self.row(z),dict(id=1,messages=[dict(content='# A\na')]))
            for fmt in ('txt','md'):
                text=self.op(z,'export',format=fmt,template='{{messages[0].content}}',preview=True)['text']
                self.assertIn('# B\nb',text)
        csv=self.add('ad,şehir\nAda,İzmir','csv')
        self.assertEqual(self.row(csv)['şehir'],'İzmir')

    def test_compare(self):
        a=self.add('{"id":1,"t":"a"}\n{"id":2,"t":"b"}\n{"id":3}')
        b=self.add('{"id":2,"t":"b"}\n{"id":1,"t":"c"}\n{"id":4}')
        out=self.op(a,'compare',other=b['id'],key='id',field='t')
        self.assertEqual(out['counts'],dict(same=1,left=1,right=1,changed=1))
        self.assertEqual(self.op(a,'compare',other=b['id'])['counts']['changed'],3)

    def test_local_models(self):
        with self.assertRaises(ValueError):
            model.endpoint({'model':dict(url='https://example.org')})
        with http.server.HTTPServer(('127.0.0.1',0),FakeModel) as srv:
            threading.Thread(target=srv.serve_forever,daemon=True).start()
            try:
                m=self.add('{"a":"hello","b":""}\n{"a":"world","b":"sabit"}')
                for kind in ('openai','ollama','kobold'):
                    cfg=dict(kind=kind,url='http://127.0.0.1:'+str(srv.server_port),name='test')
                    self.assertEqual(model.endpoint(dict(model=cfg)),['test'])
                    if kind=='kobold':
                        self.assertEqual(self.op(m,'ask',model=cfg,prompt='deneme')['text'],'Deneme')
                        continue
                    ask=self.op(m,'ask',model=cfg,prompt='say',tools=True,scope='selected',ids=[1])
                    self.assertEqual(json.loads(ask['text'])['dolu'],1)
                    self.assertEqual(ask['trace'],['alan_say'])
                    for task,k in [('fill','b'),('translate','a'),('score','a')]:
                        m=self.op(m,op='ai',model=cfg,task=task,fields=[k])['meta']
                    self.assertEqual(self.row(m),dict(a='Selam',b='Selam',puan=93))
                    self.assertEqual(self.row(m,2)['b'],'sabit')
            finally:
                srv.shutdown()

    def test_cancel(self):
        m=self.add('abc\n'*60000,'txt')
        job=doku.api(dict(cmd='start',action='mutate',id=m['id'],rev=m['rev'],
                          op='replace',field='text',term='abc',replacement='xyz'))['job']
        for _ in range(300):
            state=doku.api(dict(cmd='status',job=job))
            if state.get('progress') or state['finished']:
                break
            time.sleep(0.02)
        self.assertFalse(state['finished'])
        doku.api(dict(cmd='cancel',job=job))
        for _ in range(300):
            state=doku.api(dict(cmd='status',job=job))
            if state['finished']:
                break
            time.sleep(0.02)
        self.assertIn('error',state)
        self.assertEqual(self.row(m),{'text':'abc'})
        self.assertEqual(doku.api(dict(cmd='meta',id=m['id']))['rev'],1)

    def test_http(self):
        with http.server.ThreadingHTTPServer(('127.0.0.1',0),doku.Handler) as srv:
            threading.Thread(target=srv.serve_forever,daemon=True).start()
            try:
                def request(url,data,headers=None):
                    c=http.client.HTTPConnection('127.0.0.1',srv.server_port)
                    c.request('POST',url,data if isinstance(data,bytes) else veri.dump(data).encode(),
                              headers if headers is not None else {'X-Doku':doku.TOKEN})
                    res=c.getresponse()
                    obj=json.loads(res.read())
                    c.close()
                    return res.status,obj
                self.assertEqual(request('/api',dict(cmd='list'),{})[0],400)
                uid=request('/upload',b'{"x":2}\n')[1]['upload']
                job=request('/api',dict(cmd='start',action='import',upload=uid,name='y.jsonl',format='jsonl'))[1]['job']
                for i in range(150):
                    state=request('/api',dict(cmd='status',job=job))[1]
                    if state['finished']: break
                    time.sleep(0.05)
                self.assertEqual(self.row(state['result']),{'x':2})
            finally:
                srv.shutdown()

if __name__=='__main__':
    unittest.main(verbosity=2)
