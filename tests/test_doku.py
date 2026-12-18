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
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
folder = tempfile.TemporaryDirectory()
os.environ['DOKU_HOME']=folder.name

import doku
import veri
import model
import kalite
import cozum


def assessment():
    parts={k:dict(puan=n,gerekce=name+' için test gözlemi.') for k,name,n,_ in kalite.CRITERIA}
    parts['dogruluk']['puan']=23
    return dict(kriterler=parts,kritik_hatalar=[])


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
        elif 'Türkçe eğitim verisi editörüsün' in msg[0]['content']:
            reply=dict(role='assistant',content=veri.dump(dict(karar='incele',gerekce='Bağlam yetersiz.',oneri='')))
        elif 'tools' in req:
            fn=dict(name='alan_say',arguments='{"alan":"a"}')
            reply=dict(role='assistant',content='',tool_calls=[dict(id='test_1',type='function',function=fn)])
        else:
            reply=dict(role='assistant',content=veri.dump(assessment() if 'kriterler' in msg[0]['content'] else dict(value='Selam')))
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
                    self.assertEqual(self.row(m),dict(a='Selam',b='Selam',puan=93,puan_detay=kalite.report(assessment()['kriterler'],[])))
                    self.assertEqual(self.row(m,2)['b'],'sabit')
            finally:
                srv.shutdown()

    def test_quality_limits_and_reasons(self):
        self.assertEqual([item['maximum'] for item in doku.catalog()['rubric']], [30,20,15,15,10,5,5])
        data = assessment()
        data['toplam'] = 999
        parts, errors = kalite.validate(veri.dump(data))
        self.assertEqual(kalite.report(parts,errors)['toplam'],93)
        for value in [None, 31, -1, True, '5', 3.5]:
            bad = assessment()
            bad['kriterler']['dogruluk']['puan'] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                kalite.validate(veri.dump(bad))
        for key in data['kriterler']:
            bad = assessment()
            del bad['kriterler'][key]
            with self.assertRaises(ValueError):
                kalite.validate(veri.dump(bad))
            bad = assessment()
            bad['kriterler'][key]['gerekce'] = ' '
            with self.assertRaises(ValueError):
                kalite.validate(veri.dump(bad))
        for value in ['{"value": 95}', '{}', 'null', '123','[1,2]', 'not JSON',
                      veri.dump(dict(data,kritik_hatalar=[False])),
                      veri.dump(dict(data,kritik_hatalar=''))]:
            with self.assertRaises(ValueError):
                kalite.validate(value)

    def test_quality_preview_apply_export_undo(self):
        m = self.add('{"id":"r1","soru":"Bir artı iki?","yanıt":"Üç","puan":7}\n'
                     '{"id":"r2","soru":"Bir artı iki?","yanıt":"Üç","puan":78}')
        opts = dict(op='ai',task='score',target='puan_model',prompt='Yazımı da incele.')
        with patch.object(model,'endpoint',return_value=dict(content=veri.dump(assessment()))) as fake:
            preview = self.op(m, **opts,preview=True)
            self.assertEqual(preview['examples'][0]['report']['toplam'],93)
            self.assertNotIn('puan_model',self.row(m))
            msg = fake.call_args.args[1]
            self.assertIn('Yazımı da incele.',msg[0]['content'])
            self.assertNotIn('puan',json.loads(msg[1]['content']))
            applied = self.op(m, **opts)
            self.assertEqual(applied['scored'],2)
            m = applied['meta']
            first,second = self.row(m), self.row(m,2)
            self.assertEqual(first['puan'],7)
            self.assertEqual(first['puan_model'],93)
            self.assertEqual(second['puan_model'],93)
            self.assertIn('1. kayıt',second['puan_model_detay']['inceleme_uyarilari'][0])
            self.assertEqual(self.op(m,**opts)['changed'],0)
            self.assertNotIn('puan_model_detay',fake.call_args.args[1][1]['content'])
        rule = dict(field='puan_model_detay.kriterler.ozgunluk.puan',op='gte',term='5')
        self.assertEqual(self.op(m,'filter',rules=[rule])['filter']['count'],2)
        result = self.op(m,'export',format='jsonl')
        self.assertEqual(json.loads(Path(result['path']).read_text(encoding='utf8').splitlines()[0]),first)
        m = self.op(m,op='undo')['meta']
        self.assertEqual(self.row(m)['puan'],7)
        self.assertNotIn('puan_model', self.row(m))

    def test_quality_rejections(self):
        m = self.add('{"soru":"2+2 kaç eder?","yanıt":"5"}\n'
                     '{"messages":[{"role":"user","content":"x"},{"role":"assistant","content":"  "}]}\n'
                     '{"yanıt":"Eksik"}\n{"a":(}')
        bad = dict(assessment(),kritik_hatalar=['Temel bilgi hatası.'])
        with patch.object(model,'endpoint',side_effect=[dict(content=veri.dump(assessment())),dict(content=veri.dump(bad))]) as fake:
            res = self.op(m,op='ai',task='score')
            self.assertEqual(fake.call_count,2)
        self.assertEqual((res['rejected'],res['broken'],res['scored'],res['missing']),(1,1,2,1))
        m = res['meta']
        self.assertEqual(m['broken'],1)
        self.assertNotIn('puan',self.row(m,4))
        self.assertEqual(self.row(m,1)['puan'],93)
        self.assertIn('4 olmalı',self.row(m,1)['puan_detay']['inceleme_uyarilari'][0])
        self.assertNotIn('puan',self.row(m,2))
        self.assertEqual(self.row(m,3)['puan'],0)
        self.assertTrue(self.row(m,3)['puan_detay']['elendi'])
        self.assertEqual(self.row(m,1)['puan_detay']['kriterler']['dogruluk']['puan'],23)
        self.assertEqual(self.row(m,3)['puan_detay']['ham_toplam'],93)
        self.assertEqual(self.op(m,'filter',rules=[dict(op='eq',field='puan_detay.elendi',term='true')])['filter']['count'],1)

    def test_quality_scope_and_atomicity(self):
        m = self.add('{"soru":"A","yanıt":"B","gizli":"C"}\n{"soru":"A","yanıt":"B"}\n{"metin":"farklı"}')
        opts = dict(op='ai',task='score',fields=['soru','yanıt'],target='notum')
        with patch.object(model,'endpoint',side_effect=[dict(content=veri.dump(assessment())),dict(content='{"value":77}')]):
            with self.assertRaisesRegex(ValueError,'Kayıt 2'):
                self.op(m,**opts)
        self.assertNotIn('notum',self.row(m,1))
        with patch.object(model,'endpoint',return_value=dict(content=veri.dump(assessment()))) as fake:
            preview = self.op(m,**opts,scope='selected',ids=[2,3],preview=True)
            self.assertEqual(preview['examples'][0]['report']['toplam'],93)
            res = self.op(m,**opts,scope='selected',ids=[2,3])
            self.assertEqual((res['scored'],res['missing']),(1,1))
            self.assertEqual(self.row(m,2)['notum'],93)
            self.assertEqual(json.loads(fake.call_args.args[1][1]['content']),dict(soru='A',yanıt='B'))
        self.assertNotIn('notum',self.row(m,1))

    def test_quality_filtered_preview_and_skip(self):
        m = self.add('{"q":1}\n{"q":2}\n{"q":2}\n{"q":3}')
        m = self.op(m,'filter',rules=[dict(op='row',term='3-4')])
        opts = dict(op='ai',task='score',scope='filter',filterId=m['filter']['id'])
        with patch.object(model,'endpoint',return_value=dict(content=veri.dump(assessment()))) as fake:
            preview = self.op(m,**opts,preview=True)
            self.assertEqual(preview['examples'][0]['r'],3)
            self.assertEqual(preview['examples'][0]['report']['toplam'],93)
            self.assertEqual(fake.call_count,1)
            skipped = self.op(m,**opts,fields=['not_present'],preview=True)
            self.assertEqual((skipped['missing'],skipped['changed']),(2,0))
            self.assertEqual(fake.call_count,1)
            results = self.op(m,**opts)
            self.assertEqual(results['scored'],2)
            self.assertNotIn('puan', self.row(m,2))
            self.assertEqual(self.row(m,3)['puan_detay']['kriterler']['ozgunluk']['azami'],5)

    def test_quality_speed_and_tools(self):
        q = "Ayşe önce 22.5 km yolu 45 km/sa hızla, ardından 20 km yolu 40 km/sa hızla gidiyor. Tüm yolculuğun ortalama hızı kaç km/sa'dir?"
        r = {'messages':[dict(role='user',content=q),dict(role='assistant',content='Bu basit ortalaması değildir.')]}
        self.assertEqual(kalite.check_math(r)[0],'tutarlilik')
        r['messages'][0]['content'] = q.replace('20 km','40 km')
        self.assertIsNone(kalite.check_math(r))
        self.assertFalse(kalite.empty_answer({'messages':[dict(role='assistant',content='',tool_calls=[{}])]}))
        self.assertTrue(kalite.empty_answer({'messages':[dict(role='user',content='x')]}))

    def test_screen_storage_export_invalidation(self):
        lines = ['{"id":1,"soru":"3+4","yanıt":"7","puan":64}',
                 '{"id":2,"soru":"3+4","yanıt":"7","puan":91}',
                 '{"soru":"2+1","yanıt":"6"}', '{"soru":"a","yanıt":""}', '{"bad":',
                 '{"soru":"Sadece JSON yaz","yanıt":"```json\\n{}\\n```"}']
        m = self.add('\n'.join(lines))
        before = [self.row(m,r) for r in range(1,7)]
        with patch.object(model,'endpoint',side_effect=AssertionError('Model çağrıldı')):
            stats = self.op(m,'screen')
        self.assertEqual(stats['counts'],dict(gecti=1,incele=1,ayir=4,atla=0))
        self.assertEqual([self.row(m,r) for r in range(1,7)],before)
        rid = stats['id']
        row = doku.api(dict(cmd='row',id=m['id'],r=2,reportId=rid))
        self.assertIn('#1',row['eleme']['kontroller']['tekrar']['gerekce'])
        view = self.op(m,'screen_filter',reportId=rid,key='hesap')
        self.assertEqual(view['filter']['count'],1)
        page = doku.api(dict(cmd='page',id=m['id']))
        self.assertEqual([(r['r'],r['state']) for r in page['rows']],[(3,'ayir')])
        simple = self.op(m,'export',format='jsonl',scope='filter',filterId=view['filter']['id'])
        self.assertEqual(json.loads(Path(simple['path']).read_text('utf8')),before[2])
        export = self.op(m,'screen_export',reportId=rid)
        reports = [json.loads(line) for line in Path(export['path']).read_text('utf8').splitlines()]
        self.assertEqual(len(reports),6)
        self.assertIn('JSON ·',reports[4]['kontroller']['yapi']['gerekce'])
        self.assertEqual(reports[0]['id'],1)
        new = self.op(m,op='edit',scope='selected',ids=[3],body='{"soru":"2+1","yanıt":"3"}')['meta']
        self.assertIsNone(new['eleme'])
        self.assertIsNone(new['filter'])
        with self.assertRaises(ValueError):
            self.op(new,'screen_export',reportId=rid)
        self.op(new,'screen')
        self.assertEqual(self.op(new,op='undo')['meta']['rev'],3)
        self.assertEqual(self.row(m,3),before[2])

    def test_screen_scope_and_rollback(self):
        m=self.add('{"a":1}\n{"a":1}\n{"a":2}')
        with self.assertRaises(ValueError):
            self.op(m,'screen',checks=[])
        r=self.op(m,'screen',checks=['tekrar'],scope='selected',ids=[2])
        self.assertEqual(r['counts']['ayir'],1)
        self.assertEqual(r['total'],1)
        with patch.object(doku.on_eleme,'inspect',side_effect=ValueError('iptal')):
            with self.assertRaises(ValueError):
                self.op(m,'screen')
        m=self.op(m,'screen_filter',reportId=r['id'],key='ayir')
        new=self.op(m,'screen',scope='filter',filterId=m['filter']['id'],checks=['arac'])
        self.assertEqual(new['counts']['atla'],1)
        page=doku.api(dict(cmd='page',id=m['id']))
        self.assertEqual([x['state'] for x in page['rows']],[None,'atla',None])
        with self.assertRaises(ValueError):
            self.op(m,'screen_filter',reportId=r['id'],key='ayir')

    def test_screen_tagged_and_nested_tools(self):
        spec = {'$defs':{'elem':{'anyOf':[{'type':'integer'},{'type':'array','items':{'$ref':'#/$defs/elem'}}]}},
                'properties':{'liste':{'$ref':'#/$defs/elem'},'tip':{'enum':['a','b']}},
                'required':['liste'],'additionalProperties':False,'type':'object'}
        fn = dict(name='topla',parameters=spec)
        system = dict(role='system',content='<tools>'+veri.dump([dict(function=fn)])+'</tools>')
        def tag(args,name='topla'):
            return '<tool_call>'+veri.dump(dict(name=name,arguments=args))+'</tool_call>'
        def test(text):
            d=dict(messages=[system,dict(role='user',content='Topla'),dict(role='assistant',content=text)])
            return doku.on_eleme.inspect(d,None,['arac'])
        good=tag(dict(liste=[1,[2,3]]))
        self.assertEqual(test(good+good)['cagri'],2)
        self.assertEqual(test(good)['durum'],'gecti')
        for bad in [tag({}),tag(dict(liste=[False])),tag(dict(liste=2,tip='c')),tag(dict(liste=1,x=3)),
                    tag({},'sil'),'<tool_call>{', '<tool_call>{"name":"a","name":"b"}</tool_call>',
                    '<tool_call>[]</tool_call>']:
            self.assertEqual(test(bad)['durum'],'ayir',bad)
        self.assertEqual(test('Sayıları paylaşır mısınız?')['durum'],'atla')
        self.assertEqual(test('```json\n'+good+'\n```')['durum'],'atla')
        spec['$defs']['elem']={'$ref':'#/$defs/elem'}
        system['content']='<tools>'+veri.dump([fn])+'</tools>'
        self.assertEqual(test(good)['durum'],'incele')

    def test_screen_openai_tool_results(self):
        fn=dict(name='ara',parameters=dict(type='object',properties={'s':dict(type='string')},required=['s']))
        call=dict(id='a',type='function',function=dict(name='ara',arguments='{"s":"test"}'))
        d=dict(tools=[dict(function=fn)],messages=[dict(role='user',content='bul'),
            dict(role='assistant',content=None,tool_calls=[call])])
        def state():
            return doku.on_eleme.inspect(d,None,['yapi','arac'])['durum']
        self.assertEqual(state(),'gecti')
        d['messages'].append(dict(role='tool',tool_call_id='b',content='sonuç'))
        self.assertEqual(state(),'ayir')
        d['messages'][-1]['tool_call_id']='a'
        self.assertEqual(state(),'gecti')
        d['messages'].append(dict(role='assistant',content='Buldum.'))
        self.assertEqual(state(),'gecti')
        d['messages'][1]['tool_calls'].append(call)
        self.assertEqual(state(),'ayir')
        d['messages'][1]['tool_calls'].pop()
        del d['tools']
        self.assertEqual(state(),'incele')
        call['function']['arguments']='{'
        self.assertEqual(state(),'ayir')

    def test_screen_reference_and_code(self):
        def state(q,a):
            return doku.on_eleme.inspect(dict(soru=q,yanıt=a),None,['hesap','json','python'])['durum']
        for q,a in [('3×8','24'), ('120 min kaç h eder?','2 h'), ('30 ve 18 sayılarının EBOB ve EKOK\'unu bulun.','6, 90'),
                    ('28 Şubat 2024 bir Çarşamba günüdür. 1 gün sonra haftanın hangi günüdür ve tarih nedir?',
                     'Perşembe, 29 Şubat 2024'), ('Bu kelimeleri Türk alfabesine göre sıralayın: İpek, Işık','Işık, İpek'),
                    ('Tam olarak hesaplayın; sonuç tam sayı değilse en sade kesir olarak verin: (2/3 - 7) × 0.2 ÷ 2','-19/30'),
                    ('x\'i bulun: 3x - 18 = x - 20','x = -1'), ('Yalnızca JSON yazın.','{"a":1}')]:
            self.assertEqual(state(q,a),'gecti',q)
        self.assertEqual(state('Sadece JSON yaz','{"x":2,"x":1}'),'incele')
        self.assertEqual(state('1/0','0'),'incele')
        self.assertEqual(state('2+3','0'),'ayir')
        self.assertEqual(state('Gezi öner','Ankara'),'atla')
        self.assertEqual(state('Kod','```python\nif a:\n```'),'incele')
        sentinel=Path(folder.name)/'asla'
        self.assertEqual(state('Kod',f'```python\nopen({str(sentinel)!r}, "w").close()\n```'),'gecti')
        self.assertFalse(sentinel.exists())

    def test_json_repair_explanations(self):
        check=doku.on_eleme.json_answer
        q=("Aşağıdaki JSON geçersiz. Düzeltilmiş hâlini bir json kod bloğunda ver, ardından yaptığın değişiklikleri sırala.\n\n"
           "{\n// not\n'x': [True, None]\n'y': 'https://ornek.test/True,}',\n}")
        raw='{"y":"https://ornek.test/True,}","x":[true,null]}'
        block='```json\n'+raw+'\n```'
        notes=["Sondaki fazla virgül kaldırıldı.","Tek tırnaklar çift tırnakla değiştirildi.",
               "İki öğe arasındaki eksik virgül eklendi.","JSON'da izin verilmeyen yorum satırı kaldırıldı.",
               "Python sabitleri (True/False/None) true/false/null ile değiştirildi."]
        answer=block+'\n\nDeğişiklikler:\n- '+'\n- '.join(notes)
        result=check(q,answer)
        self.assertEqual(result[0],'gecti')
        self.assertEqual(result[2]['dogrulanan_madde'],5)
        self.assertEqual(check(q,answer.replace('\n','\r\n'))[0],'gecti')
        for bad in [raw,block,block+'\nBaşka metin',block+'\n'+answer,'Önsöz\n'+answer,
                    answer.replace('```\n\n',''),answer.replace('```json','```python'),
                    answer.replace('true,null','1,null'),answer.replace('true,null','null,true'),
                    answer.replace('true,null','True,null'),answer.replace('true,null','true,NaN'),
                    answer.replace('true,null','true'),answer.replace('"x":','"x":0,"x":'),
                    answer.replace('https://','http://'),answer.replace(notes[1],notes[2]),
                    answer.replace(notes[0],"Anahtarlar çift tırnak içine alındı."),
                    answer.replace("True/False/None","true/false/null"),
                    answer.rsplit('\n',1)[0],answer+'\n- '+notes[0],answer+'\nEk metin',None]:
            self.assertEqual(check(q,bad)[0],'incele',bad)

    def test_json_repair_raw(self):
        check=doku.on_eleme.json_answer
        prefix="Bu JSON ayrıştırılamıyor. Hiçbir değeri değiştirmeden düzelt ve yalnızca düzeltilmiş JSON'u döndür.\n\n"
        q=prefix+'{sayilar: [1, 2], "aktif": False,}'
        raw='{"aktif":false,"sayilar":[1,2]}'
        self.assertEqual(check(q,raw)[0],'gecti')
        self.assertEqual(check(q,json.loads(raw))[0],'gecti')
        self.assertEqual(check(prefix+'{a: 1.0000000000000001}', '{"a":1.0}')[0],'incele')
        for bad in ['```json\n'+raw+'\n```',raw+'\n- Açıklama',raw+raw,
                    raw.replace('false','0'),raw.replace('1,2','2,1'),raw.replace('1,2','1.0,2'),
                    raw.replace('sayilar','isim'),raw.replace('false','Infinity')]:
            self.assertEqual(check(q,bad)[0],'incele',bad)
        for source in [raw,'{"x":1,"x":2,}','{a:call()}','{a:01}','{a:1,,}','{a:}', '{a:[,]}']:
            self.assertEqual(check(prefix+source,raw)[0],'incele',source)
        self.assertEqual(check('Bu CSV’yi bir JSON dizisine dönüştür. Yalnızca sonucu yaz.', '[]\nnot')[0],'incele')
        self.assertEqual(check('Bir örnek ver','```json\n{}')[0],'incele')
        self.assertEqual(check('Bir örnek ver','```json\n{}\n```')[0],'gecti')
        self.assertEqual(check('Sadece JSON yaz','```json\n{}\n```')[0],'incele')
        self.assertIsNone(check('Bu JSON dizisini CSV’ye dönüştür. Yalnızca sonucu yaz.', 'a,b'))

    def test_json_repair_groups(self):
        q='JSON verisini düzelt. JSON kod bloğunda ver ve değişiklikleri sırala.\n\n{ilk:1}'
        answer='```json\n{"ilk":1}\n```\n1. Anahtarlar çift tırnak içine alındı.'
        items=[dict(soru=q,yanıt=answer),dict(soru=q,yanıt=answer.replace('ilk','son')),
               dict(soru='Düzelt ve yalnızca JSON döndür.\n{x:1}',yanıt='{"x":1}'),
               dict(soru='Yalnızca JSON yaz',yanıt='[]')]
        m=self.add('\n'.join(veri.dump(x) for x in items))
        s=self.op(m,'screen',checks=['json'])
        self.assertEqual(s['counts'],dict(gecti=3,incele=1,ayir=0,atla=0))
        self.assertEqual(s['json_repairs']['items'],1)
        self.assertEqual(s['json_repairs']['groups']['json_aciklamali']['passed'],1)
        for key,n in [('json_sade',1),('json_aciklamali',2),('json',1)]:
            f=self.op(m,'screen_filter',reportId=s['id'],key=key)
            self.assertEqual(f['filter']['count'],n)
        exp=self.op(m,'screen_export',reportId=s['id'])
        first=json.loads(Path(exp['path']).read_text('utf8').splitlines()[0])['kontroller']['json']
        self.assertEqual(first['onarim'],'aciklamali')
        self.assertEqual(first['degisiklikler'],['Anahtarlar çift tırnak içine alındı.'])

    def test_clean_text(self):
        inspect=doku.on_eleme.inspect
        d={'messages':[{'role':'user','content':'Yol ne kadar?'},
                       {'role':'assistant','content':'Yola çıkınİki şehir arası 1248kms km, yolculuk 17 saat saat sürer.'}]}
        report=inspect(d,None,['temizlik'])
        issues=report['kontroller']['temizlik']['bulgular']
        self.assertEqual({v['yazilan'] for v in issues},{'çıkınİki','1248kms km','17 saat saat'})
        for issue in issues:
            self.assertEqual(issue['ileti'],2)
            self.assertTrue(d['messages'][1]['content'][issue['konum']-1:].startswith(issue['yazilan']))
        for s in ['Her gün gün doğarken yavaş yavaş yürür. Sık sık mola verir.',
                  'Harf harf ayır. Adım adım yaz. Bison bison bison.',
                  'Yıl yıl, saat saat izleyin.', 'En büyük kupa Kupa A’dır.',
                  'Örnek `veriModulu` içinde `[[1, 2]]`', 'https://ornek.test/bulunİki']:
            self.assertNotEqual(inspect(dict(soru='Örnek',yanıt=s),None,['temizlik'])['durum'],'incele')
        for s in ['Reklamı geç', 'Şimdi sepete ekle!', '[[Eski bağlantı]', 'Sayfa <div>artık</div>',
                  'Bunun sonucunu açıklarken son bölümü de belirttim ancak']:
            self.assertEqual(inspect(dict(soru='Nedir?',yanıt=s),None,['temizlik'])['durum'],'incele',s)

    def test_turkish_language(self):
        def check(q,a,lang='tr'):
            return doku.on_eleme.inspect(dict(soru=q,yanıt=a,language=lang),None,['dil'])['durum']
        self.assertEqual(check('Bugün hava nasıl?','This is the answer to your question.'),'incele')
        self.assertEqual(check('Complete the following phrase: Ankara','başkenttir.'),'incele')
        self.assertEqual(check('Bir metin','Merhaba, d\u00c3\u00bcnya.'),'incele')
        self.assertEqual(check('Açıkla','Bu sözcük bozu\ufffd.'),'incele')
        for q,a in [('Bunu İngilizceye çevir','This is the answer to your question.'),
                    ('Bir alıntı','“This is the answer to your question.”'),
                    ('Kod yaz','```python\nif x in a and y in a: print("yes")\n```'),
                    ('Eserin adı nedir?','The Lord of the Rings'),
                    ('Filmler?','Örnekler The Sons of Great Bear (Almanya, 1966), The Oil, the Baby and the Transylvanians (Romanya, 1981).')]:
            self.assertNotEqual(check(q,a),'incele',a)
        self.assertEqual(check('Hello','This is the answer.','en'),'atla')

    def test_grounding(self):
        def check(ctx,a,**extra):
            row={'soru':'Yalnızca kaynağı kullan.\nBağlam:\n'+ctx+'\n\nSoru: Sonuç ne?', 'yanıt':a,**extra}
            return doku.on_eleme.inspect(row,None,['baglam'])['kontroller']['baglam']
        self.assertEqual(check('Mart ayında beş maç yaptı.','Mart 2016’da 5 maç yaptı.')['bulgular'][0]['tur'],'Yıl')
        self.assertEqual(check('Bilet 30 TL.','Bilet 30 avro.')['bulgular'][0]['tur'],'Birim')
        self.assertEqual(check('Ankara’da yaşıyor.','Ayşe Yılmaz orada yaşıyor.')['bulgular'][0]['tur'],'Özel ad')
        self.assertEqual(check('Bilet 3.500 TL.','Bilet 3500 TL.')['durum'],'gecti')
        self.assertEqual(check('Giriş ücretsiz.','Verilen metinde bilgi bulunmuyor.',subcategory='rag_qa_unanswerable')['durum'],'gecti')
        self.assertEqual(check('Giriş ücretsiz.','Bilet pahalı.',subcategory='rag_qa_unanswerable')['durum'],'incele')
        report=doku.on_eleme.inspect(dict(context='Oran %40.',question='Oranı söyle',answer='Oran %25.'),None,['baglam'])
        self.assertEqual(report['durum'],'incele')
        self.assertEqual(doku.on_eleme.inspect({'soru':'Yıl?','yanıt':'2026'},None,['baglam'])['durum'],'atla')

    def test_passage_offset_and_boundaries(self):
        import ortak_metin
        for width in (20,25):
            seq=tuple('sözcük'+str(i) for i in range(width))
            for offset in range(14):
                p=ortak_metin.Passages(width)
                self.assertEqual(p.add(1,('baş',)*offset+seq+('son',)),{})
                self.assertEqual(p.add(2,('fark',)+seq),{1:(width,1,offset)})
                self.assertFalse(p.add(3,('yeni',)+seq[1:]))
        p=ortak_metin.Passages(25)
        self.assertFalse(p.add(1,seq+seq))
        self.assertEqual(p.add(2,seq+seq),{1:(50,0,0)})

    def test_shared_sources(self):
        passage=' '.join('kelime'+str(i) for i in range(30))
        records=[
            dict(soru='Tarif nedir?',yanıt='Bilinmiyor',context='Ön bilgi. '+passage),
            dict(messages=[dict(role='user',content='Bağlam:\n'+passage+' başka bilgi\nSoru: Burası neresi?'),
                           dict(role='assistant',content='Burası Ankara.')]),
            dict(text=passage.upper().replace(' ','\n')),
            dict(text='Kısa bir örnek.'),
        ]
        # Türkçe büyük İ ile ASCII I birbirinden ayrılır.
        records[2]['text']=records[2]['text'].replace('I','İ')
        m=self.add('\n'.join(veri.dump(x) for x in records))
        s=self.op(m,'screen',checks=['paragraf'])
        self.assertEqual(s['overlap']['paragraf']['pairs'],3)
        self.assertEqual(s['counts'],dict(ayir=0,incele=0,gecti=3,atla=1))
        self.assertEqual(self.op(m,'screen_filter',key='paragraf_es',reportId=s['id'])['filter']['count'],3)
        export=self.op(m,'screen_export',reportId=s['id'])
        row=json.loads(Path(export['path']).read_text().splitlines()[0])
        hits=row['kontroller']['paragraf']['eslesmeler']
        self.assertEqual([(x['eslesen'],x['kelime']) for x in hits],[(2,30),(3,30)])
        partial=self.op(m,'screen',scope='selected',ids=[2],checks=['paragraf'])
        self.assertEqual(partial['overlap']['paragraf']['links'],2)
        self.assertNotIn('pairs',partial['overlap']['paragraf'])
        self.assertEqual(self.row(m),records[0])

    def test_answers_independent_of_prompt(self):
        answer='Her sabah bahçede duran küçük çam ağacını dikkatle kontrol ederim.'
        docs=[dict(soru='Ne yaparsın?',yanıt=answer),
              dict(question='Bana bir anı anlatabilir misiniz?',answer=answer.replace('sabah','sabah,').replace('ederim.','ederim!')),
              dict(soru='3+4',yanıt='7'),dict(soru='2+5',yanıt='7'),
              dict(soru='Çıktı?',yanıt='{"metin": "'+answer+'"}'),
              dict(soru='Başka örnek',yanıt='Her sabah bahçede duran küçük çam ağacını dikkatle kontrol ediyorum.')]
        m=self.add('\n'.join(map(veri.dump,docs)))
        for tools in (['yanit_benzer'],['paragraf','yanit_benzer','celiski']):
            s=self.op(m,'screen',checks=tools)
            self.assertEqual(s['overlap']['yanit_benzer']['pairs'],3)
            tags={g['name']:k for k,g in s['text_groups'].items()}
            f=self.op(m,'screen_filter',reportId=s['id'],key=tags['Aynı yanıt'])
            self.assertEqual(f['filter']['count'],2)
            info=doku.api(dict(cmd='row',id=m['id'],r=2,reportId=s['id']))['eleme']
            self.assertEqual(info['kontroller']['yanit_benzer']['eslesen'],1)
            self.assertEqual(info['durum'],'incele')
        self.assertEqual(self.row(m,2),docs[1])

    def test_short_reply_and_variable_numbers(self):
        docs=[dict(soru='Ülke?',yanıt='Amerika Birleşik Devletleri'),
              dict(soru='Bir örnek yaz.',yanıt='Örneğin Amerika Birleşik Devletleri bu listede bulunur.'),
              dict(soru='İlk yıldız',yanıt='Birinci yıldızın Dünya ile arasındaki mesafe yaklaşık 150 ışık yılıdır.'),
              dict(soru='İkinci yıldız',yanıt='İkinci yıldızın Dünya ile arasındaki mesafe yaklaşık 170 ışık yılıdır.')]
        m=self.add('\n'.join(map(veri.dump,docs)))
        s=self.op(m,'screen',checks=['yanit_benzer','celiski'])
        self.assertEqual(s['overlap']['yanit_benzer']['pairs'],2)
        self.assertEqual(s['overlap']['celiski']['pairs'],0)
        self.assertEqual(s['counts']['incele'],0)
        self.assertIn('Kısa yanıt diğerinde geçiyor',[v['name'] for v in s['text_groups'].values()])

    def test_passage_report_caps(self):
        import ortak_metin
        text=' '.join('sözcük'+str(i) for i in range(25))
        m=self.add('\n'.join(veri.dump(dict(text=text)) for _ in range(5)))
        with patch.object(ortak_metin,'LIMIT',2),patch.object(ortak_metin,'BUCKET',3):
            s=self.op(m,'screen',checks=['paragraf'])
        self.assertTrue(s['overlap']['paragraf']['limited'])
        doc=doku.api(dict(cmd='row',id=m['id'],r=1,reportId=s['id']))['eleme']
        item=doc['kontroller']['paragraf']
        self.assertEqual(item['adet'],4)
        self.assertEqual(len(item['eslesmeler']),2)

    def test_contradiction_rules(self):
        import celiski
        for a,b in [('Evet.', 'Hayır.'), ('Süre 10 gün.', 'Süre 15 gün.'),
                    ('Yol açık.', 'Yol kapalı.'), ('Kum suyu geçirir.', 'Kum suyu geçirmez.'),
                    ('Bu ürün güvenlidir.', 'Bu ürün güvenli değildir.'),
                    ('Giriş var.', 'Giriş yok.')]:
            self.assertTrue(celiski.conflict(a,b,True),(a,b))
        for a,b in [('Metinde bilgi yok.', 'Bilgi var.'), ('1 km','1000 m'),
                    ('Bu doğru değil.', 'Bu yanlış.'),('Saat 10 veya 11','Saat 12 veya 13')]:
            self.assertFalse(celiski.conflict(a,b,True),(a,b))

    def test_conflict_scope_and_shared_explanation(self):
        start='Bu bölgedeki toprağın bileşimi ve tabaka kalınlığı önemlidir. '
        docs=[dict(soru='Bu toprak nasıl olur?',yanıt=start+'Kalın bir tabakaya sahip toprak su geçirgen yapıda değildir.'),
              dict(soru='Katmanların özelliklerini açıkla.',yanıt=start+'Kalın bir tabakaya sahip toprağın yapısı su geçirgendir.'),
              dict(soru='Kar yağdı mı?',yanıt='Evet.',context='Dün kar yağdı.'),
              dict(soru='Kar yağdı mı?',yanıt='Hayır.',context='Bugün hava açıktı.'),
              dict(soru='Köprü açık mı?',yanıt='Evet.'),
              dict(soru='Köprü açık mı',yanıt='Hayır.'),
              dict(soru='Kar yağdı mı?',yanıt='Evet.',context='Bugün hava açıktı.',subcategory='rag_qa_unanswerable')]
        m=self.add('\n'.join(map(veri.dump,docs)))
        for tools in (['celiski'],['paragraf','celiski','yanit_benzer']):
            s=self.op(m,'screen',checks=tools)
            self.assertEqual(s['overlap']['celiski']['pairs'],2)
            self.assertEqual(s['tools']['celiski']['incele'],4)
            f=self.op(m,'screen_filter',reportId=s['id'],key='celiski')
            self.assertEqual(f['filter']['count'],4)
            doc=doku.api(dict(cmd='row',id=m['id'],r=1,reportId=s['id']))['eleme']
            hit=doc['kontroller']['celiski']['eslesmeler'][0]
            self.assertIn('değildir',hit['kesit'])
            self.assertIn('geçirgendir',hit['diger'])

    def test_similarity_groups(self):
        import benzer
        for q,x,y in [('Öncüller: 1. Bütün %s ressamdır. Sonuç: Bazı ressamlar şairdir. Bu sonuç öncüllerden çıkar mı?', 'şairler', 'dağcılar'),
                      ('Kodu açıkla. ```python\ntext = "%s"\n```', 'patates', 'kitap')]:
            self.assertTrue(benzer.different_inputs(benzer.normalize(q%x),benzer.normalize(q%y)))
        data=[dict(soru='Kent nerede?',yanıt='Batıda.',context='Kent batıda.'),
              dict(soru='Kent nerede?',yanıt='Bilinmiyor.',context='Kent büyük.'),
              dict(soru='Başkent hangisi?',yanıt='Ankara'),
              dict(soru='Başkent hangisi',yanıt='İstanbul'),
              dict(soru='Bir bahçe nasıl sulanır?',yanıt='Güneş battıktan sonra bitkilere su verilir.'),
              dict(soru='Bir bahçe nasıl sulanır?',yanıt='Güneş battıktan sonra bitkilere su verilir!'),
              dict(soru='Bu uzun denklemi çözün 5 + 3 = x, sonucu bulun.',yanıt='Bir işlem kullanmak yeterli.'),
              dict(soru='Bu uzun denklemi çözün 5 − 3 = x, sonucu bulun.',yanıt='Bir işlem kullanmak yeterli.'),
              dict(soru='İki şehir söyle?',yanıt='1.İzmir\n2.Bolu'),
              dict(soru='İki şehir söyle ?',yanıt='1. İzmir\n\n2. Bolu')]
        m=self.add('\n'.join(veri.dump(d)for d in data))
        s=self.op(m,'screen',checks=['benzer'])
        self.assertEqual(s['counts']['incele'],3)
        whitespace=doku.api(dict(cmd='row',id=m['id'],r=10,reportId=s['id']))['eleme']['kontroller']['benzer']
        self.assertEqual(whitespace['tur'],'yakin')
        self.assertIn('boşluk',whitespace['gerekce'])
        tags={g['name']:k for k,g in s['text_groups'].items()}
        self.assertIn('Benzer şablon',tags)
        f=self.op(m,'screen_filter',reportId=s['id'],key=tags['Aynı soru, farklı bağlam'])
        self.assertEqual(f['filter']['count'],2)
        self.assertEqual(self.op(m,'screen_filter',reportId=s['id'],key='benzer')['filter']['count'],3)
        small=self.op(m,'screen',scope='selected',ids=[4],checks=['benzer'])
        result=doku.api(dict(cmd='row',id=m['id'],r=4,reportId=small['id']))['eleme']
        self.assertEqual(result['kontroller']['benzer']['eslesen'],3)
        self.assertEqual(self.row(m,4),data[3])

    def test_context_numbers(self):
        import baglam
        cases=[
            ('Yirmi beş bölüm.', '25 bölüm.', '26 bölüm.'),
            ('On dördüncü sırada.', '14. sırada.', '15. sırada.'),
            ('691-92 yıllarında yapıldı.', '691–692 yılları.', '691–693 yılları.'),
            ('18 Aralık-28 Aralık 1995.', '10 gün.', '11 gün.'),
            ('2 Nisan 1945’te başlatılmış, 13 Nisan 1945’te sona ermiş.', '11 gün.', '12 gün.'),
            ('686 tarihli metin.', '7. yüzyıl.', '8. yüzyıl.'),
            ('19. yüzyılın sonunda başladı.', '19. yüzyılda.', '17. yüzyılda.'),
            ('3 579 545 Hz.', '3.579.545 Hz.', '3.579.544 Hz.'),
            ('Bir şişenin 12 katı. Toplam 9 litredir.', '0,75 litre.', '0,85 litre.'),
            ('Yaklaşık 7.8 ışık yılı uzakta.', 'Yaklaşık 73,8 trilyon kilometre.', 'Yaklaşık 83,8 trilyon kilometre.')]
        for c,good,bad in cases:
            with self.subTest(c=c):
                self.assertEqual(baglam.check({'context':c},'Soru?',good)[0],'gecti')
                self.assertEqual(baglam.check({'context':c},'Soru?',bad)[0],'incele')

    def test_context_product_only_with_evidence(self):
        import baglam
        c='Uzaklık yaklaşık 7.8 ışık yılıdır.'
        q='7,8 ışık yılı, bir ışık yılını 9,46 trilyon kilometre alırsak kaç kilometre?'
        a='7,8 × 9,46 = 73,788. Yaklaşık 73,8 trilyon kilometre.'
        other=('Uzunluk 12,5 metre.', '12,5 ile 2,25 çarpılırsa?', '12,5 * 2,25 = 28,125.')
        for src,question,answer in [(c,q,a),other]:
            result=baglam.check({'context':src},question,answer)
            self.assertEqual(result[0],'gecti')
            self.assertEqual(result[2]['istisnalar'][1]['yazilan'],answer.split(' = ')[1].split('.')[0])
        for src,question,answer in [
                (c,q,a.replace('73,788','73,789')), (c,q,a.replace('73,8 ','73,9 ')),
                (c,q,a.replace('×','+')), (c,q.replace('9,46','9,44'),a),
                ('Uzaklık 8,4 ışık yılıdır.',q,a), (c,q,a+' Başka bir değer 73,788.'),
                (c,q,a.replace('9,46','9,47')), (c,q,a.replace('73,788','73,7885')),
                (c,q,a.replace('73,788','73,788 milyar'))]:
            with self.subTest(question=question,answer=answer):
                self.assertEqual(baglam.check({'context':src},question,answer)[0],'incele')

    def test_context_share_only_for_explicit_examples(self):
        import baglam
        c='Metindeki pay %20.'
        a=('Güncel tutarın %20’si ayrılır. Örneğin 100 birim varsa bu pay 20 birimdir. '
           'Para 80 birime düşerse aynı oran 16 birime karşılık gelir.')
        def check(source,text):
            return baglam.check({'context':source},'Nasıl hesaplanır?',text)
        result=check(c,a)
        self.assertEqual(result[0],'gecti')
        self.assertEqual([i['yazilan'] for i in result[2]['istisnalar']],['100','80','16'])
        self.assertEqual(check('Pay %15.','Pay %15. Örnek olarak 200 birim için tutar 30 birimdir.')[0],'gecti')
        for src,answer in [
                (c,a.replace('16 birime','17 birime')), (c,a.replace('20 birimdir','19 birimdir')),
                (c,a.replace('80 birime','90 birime')), ('Pay %18.',a),
                (c,a.replace('Örneğin','Bu ay')), (c,a.replace('16 birime','16 liraya')),
                (c,a.replace('100 birim','100 litre')), (c,a+' Gerçek bakiye 80.'),
                (c,a.replace('%20','%25')), (c,a.replace('aynı oran','başka oran'))]:
            with self.subTest(src=src,answer=answer):
                self.assertEqual(check(src,answer)[0],'incele')

    def test_context_paired_pronoun_preserves_unrelated_warnings(self):
        import baglam
        row={'context':'Listedeki ülkeler Endonezya ve Japonya.'}
        answer='İki seçenek var. Biri Endonezya, diğeri Japonya.'
        def check(text):
            return baglam.check(row,'Hangileri?',text)
        self.assertEqual(check(answer)[0],'gecti')
        for text in (answer.replace('Endonezya','Almanya'),answer.replace('Endonezya','Endonezya Kalesi'),
                     answer.replace('var.','var,'),answer.replace(', diğeri Japonya',''),
                     answer+' Yeni adres Örnek Limanı.'):
            with self.subTest(text=text):
                self.assertEqual(check(text)[0],'incele')

    def test_context_exceptions_do_not_change_records(self):
        rows=[dict(id='ornektir',messages=[
            dict(role='user',content='Bağlam: Kaynakta örnek pay %15.\nSoru: Nasıl uygulanır?'),
            dict(role='assistant',content='Pay %15. Örneğin 200 birim varsa pay 30 birimdir.')])]
        original=json.dumps(rows,ensure_ascii=False)
        report=doku.on_eleme.inspect(rows[0],None,['baglam'])
        self.assertEqual(report['durum'],'gecti')
        self.assertTrue(report['kontroller']['baglam']['istisnalar'])
        self.assertEqual(json.dumps(rows,ensure_ascii=False),original)

    def test_context_names(self):
        import baglam
        for c,a in [('ABD merkezli.', 'Amerika Birleşik Devletleri merkezli.'),
                    ('Yelbiz de denir.', 'Adları Yelbiz olarak geçer.'),
                    ('Eski ortaçağ mimarisi.', 'Orta Çağ mimarisi.'),
                    ('Tarihi İngiltere kuruldu.', 'Historic England kuruldu.')]:
            res=baglam.check({'context':c},'Kurum?',a)
            self.assertEqual(res[0],'gecti',a)
            self.assertTrue(res[2].get('istisnalar'))
        res=baglam.check({'context':'Mart ayında ABD merkezli.'},'Ne zaman?',
                         'Mart 2016’da Amerika Birleşik Devletleri ve Ayşe Yılmaz.')
        self.assertEqual([x['tur']for x in res[2]['bulgular']],['Yıl','Özel ad'])

    def test_definition_or_duplicate(self):
        for a,expected in [('Programlanabilir termostat termostat türüdür.','gecti'),
            ('Termostat termostat türüdür. Ayarları ayarları kaydet.','incele'),
            ('Bir milyar milyar varlık.','gecti'),('17 saat saat sürdü.','incele'),
            ('Özgün adı (Arapça: عمر حسن احمد البشير) burada.','gecti'),
            ('Özgün adı (Arapça: عمر حسن احمد البشير). This is the answer to your question.','incele')]:
            row={'question':'Açıkla','answer':a}
            self.assertEqual(doku.on_eleme.inspect(row,None,['temizlik','dil'])['durum'],expected,a)

    def test_variants(self):
        import benzer
        def inspect(q,a,b,c):
            return benzer.variant(*map(benzer.normalize,(q,a,b,c)),q,b,a==c)
        self.assertTrue(inspect('Bora 3 gün çalıştı','Bora 3 gün','Esra 3 gün çalıştı','Esra 3 gün'))
        self.assertFalse(inspect('Bora 3 gün çalıştı','Bora 3 gün','Esra 3 gün çalıştı','Esra 4 gün'))
        self.assertFalse(inspect('Süre 3 gün önce','3 gün önce','Süre 3 gün sonra','3 gün sonra'))
        q='Bu sayının bir çift sayı olup olmadığını kontrol eder misin?'
        other='Bu sayının çift sayı olup olmadığını benim için kontrol eder misin?'
        a='<tool_call>{"name":"check","arguments":{}}</tool_call>'
        self.assertTrue(inspect(q,a,other,a))
        self.assertFalse(inspect(q,a,other,a.replace('check','Check')))

    def test_review_export_scope_and_advice(self):
        rows = [dict(id=i,soru='3+4',yanıt='7') for i in (1,2,3)]
        m = self.add('\n'.join(map(veri.dump,rows)))
        def packages(rid):
            result = self.op(m,'review_export',reportId=rid)
            return [json.loads(s) for s in Path(result['path']).read_text('utf8').splitlines()]
        with patch.object(model,'endpoint',side_effect=AssertionError('Model çağrıldı')):
            s = self.op(m,'screen',checks=['tekrar'])
            self.assertEqual(s['review']['matches'],2)
            pair, other = packages(s['id'])
        self.assertEqual((pair['kayit'],pair['ilgili'][0]['kayit']),(rows[1],rows[0]))
        self.assertIsNone(other['karar'])
        self.assertFalse(other['eksik_baglam'])
        args = dict(reportId=s['id'],r=2)
        suggestion = dict(karar='cikar',gerekce='İlk satırla aynı.',oneri='')
        with patch.object(model,'endpoint',return_value=dict(content=veri.dump(suggestion))) as fake:
            advice = self.op(m,'review_model',**args)
            self.assertEqual(advice['gorus'],suggestion)
            self.assertEqual(json.loads(fake.call_args.args[1][1]['content']),pair)
        for raw in ['{}','{"karar":"sil"}',veri.dump(dict(suggestion,body='{}')),
                    veri.dump(dict(suggestion,karar='duzelt')), '{"gerekce":1,"gerekce":2}']:
            with patch.object(model,'endpoint',return_value=dict(content=raw)), self.assertRaises(ValueError):
                self.op(m,'review_model',**args)
        self.assertEqual([self.row(m,r) for r in range(1,4)],rows)
        newer = self.op(m,'screen',checks=['tekrar'],scope='selected',ids=[2])
        with self.assertRaises(ValueError):
            packages(s['id'])
        only, = packages(newer['id'])
        self.assertEqual(only['ilgili'],[])
        self.assertTrue(only['eksik_baglam'])
        self.assertEqual(only['eklenmeyen_satirlar'],[1])

    def test_review_call_signature(self):
        def row(q, args):
            return veri.dump(dict(messages=[dict(role='user',content=q),dict(role='assistant',
                content='<tool_call>'+veri.dump(dict(name='ara',arguments=args))+'</tool_call>')]))
        m = self.add('\n'.join([row('Adres',dict(a=1,b='2')),row('Başka amaç',dict(b='2',a=1)),
                                row('Tür farklı',dict(a=1,b=2))]))
        s = self.op(m,'screen',checks=['cagri_tekrari'])
        self.assertEqual(s['review'],dict(matches=1,match_percent=33.333,flagged=1,percent=33.333,closable=0))
        self.assertEqual(s['counts']['ayir'],0)
        x = doku.api(dict(cmd='row',id=m['id'],r=2,reportId=s['id']))
        self.assertEqual(x['eleme']['kontroller']['cagri_tekrari']['eslesen'],1)

    def test_review_one_sign_and_undo(self):
        row = dict(messages=[dict(role='user',content='Ne dedi?'),
                             dict(role='assistant',content='Ali dedi “Günaydın.')])
        second = dict(soru='Açıklar mısın?',yanıt='Kedi (evcil hayvan')
        m = self.add(veri.dump(row)+'\n'+veri.dump(second))
        s = self.op(m,'screen',checks=['bicim'])
        self.assertEqual(s['review']['closable'],2)
        args = dict(reportId=s['id'],r=1)
        preview = self.op(m,'review_close',preview=True,**args)
        self.assertEqual(self.row(m),row)
        self.assertEqual(preview['after']['messages'][1]['content'],'Ali dedi “Günaydın.”')
        for bad in [dict(confirm=True),dict(token=preview['token']),dict(token=preview['token'],confirm=True,r=2)]:
            with self.assertRaises(ValueError):
                self.op(m,'review_close',**{**args,**bad})
        after = self.op(m,'review_close',**args,confirm=True,token=preview['token'],
                        body='{}',op='delete',scope='all')['meta']
        self.assertIsNone(after['eleme'])
        self.assertEqual(self.row(after),preview['after'])
        self.assertEqual(self.row(after,2),second)
        with self.assertRaises(ValueError):
            self.op(after,'review_close',preview=True,**args)
        undone = self.op(after,op='undo')['meta']
        self.assertEqual(self.row(undone),row)

    def test_review_refuses_ambiguous_edits(self):
        rows = [dict(soru='Ne?',yanıt=a) for a in [
            'Dosya (x[0]', 'Konu (iç (ayrıntı','Yıl (2024','Ali "deneme', 'Konu (örnek. Sonra',
            'Asal mı (a+b','Türkçe (örnek\nbaşka','Ekli tek sözcük\'']]
        rows += [dict(soru=q,yanıt='Konu (örnek') for q in ['A) Boş B) Dolu','Açık parantezi aynen yaz','Python kodu']]
        rows.append(dict(messages=[dict(role='user',content='Ne?'),dict(role='assistant',content='Konu (örnek')]*2))
        m = self.add('\n'.join(map(veri.dump,rows)))
        s = self.op(m,'screen',checks=['bicim'])
        self.assertEqual(s['review']['closable'],0)
        for i,row in enumerate(rows,1):
            with self.assertRaises(ValueError):
                self.op(m,'review_close',reportId=s['id'],r=i,preview=True)
            self.assertEqual(self.row(m,i),row)

    def test_review_local_transport_and_download(self):
        m = self.add('{"soru":"Soru","yanıt":""}')
        s = self.op(m,'screen',checks=['yapi'])
        with http.server.ThreadingHTTPServer(('127.0.0.1',0),FakeModel) as fake, \
             http.server.ThreadingHTTPServer(('127.0.0.1',0),doku.Handler) as app:
            for server in (fake,app):
                threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                for kind in ('ollama','openai'):
                    cfg = dict(kind=kind,name='test',url=f'http://127.0.0.1:{fake.server_port}')
                    result = self.op(m,'review_model',r=1,reportId=s['id'],model=cfg)
                    self.assertEqual(result['gorus']['karar'],'incele')
                with self.assertRaises(ValueError):
                    self.op(m,'review_model',r=1,reportId=s['id'],model=dict(url='https://example.org'))
                packet = self.op(m,'review_export',reportId=s['id'])
                with contextlib.closing(http.client.HTTPConnection('127.0.0.1',app.server_port)) as client:
                    client.request('GET','/download/'+packet['file'])
                    response = client.getresponse()
                    self.assertEqual(response.status,200)
                    self.assertEqual(json.loads(response.read())['kayit'],self.row(m))
            finally:
                fake.shutdown()
                app.shutdown()

    def test_review_mcp_read_only(self):
        import inceleme_mcp
        raw = b'{"sema":"doku.inceleme.v1","satir":1}\n'*2
        source = io.BytesIO(raw)
        package = inceleme_mcp.Package(source)
        def msg(i,method,**kwargs):
            return dict(jsonrpc='2.0',id=i,method=method,params=kwargs)
        def call(i,**args):
            return msg(i,'tools/call',name='inceleme_oku',arguments=args)
        req = [msg(0,'initialize',protocolVersion='2025-06-18'),
               dict(jsonrpc='2.0',method='notifications/initialized'),
               msg(1,'tools/list'),call(2),call(3,baslangic=2),call(4,path='/tmp'),call(5,adet=11),
               msg(6,'tools/call',name='delete',arguments={})]
        out = io.BytesIO()
        inceleme_mcp.serve(package,io.BytesIO('\n'.join(map(veri.dump,req)).encode()),out)
        replies = [json.loads(s) for s in out.getvalue().splitlines()]
        self.assertEqual(len(replies),7)
        self.assertTrue(replies[1]['result']['tools'][0]['annotations']['readOnlyHint'])
        self.assertEqual(json.loads(replies[2]['result']['content'][0]['text'])['sonraki'],2)
        self.assertIsNone(json.loads(replies[3]['result']['content'][0]['text'])['sonraki'])
        self.assertTrue(all('error' in x for x in replies[4:]))
        self.assertEqual(source.getvalue(),raw)


    def test_screen_file(self):
        src=Path(folder.name)/'otomatik.jsonl'
        text='{"question":"3+4","answer":"8"}\n'
        src.write_text(text,encoding='utf-8')
        before=doku.catalog()['files']
        result=doku.screen_file(src,['hesap'])
        self.assertEqual(result['summary']['counts']['ayir'],1)
        self.assertEqual(json.loads(Path(result['report']).read_text('utf8'))['durum'],'ayir')
        self.assertEqual(src.read_text('utf8'),text)
        self.assertEqual(doku.catalog()['files'],before)

    def test_screen_no_call_filter(self):
        d=dict(tools=[dict(name='ara',parameters=dict(type='object'))],
               messages=[dict(role='user',content='Ara'),dict(role='assistant',content='Neyi arayayım?')])
        m=self.add(veri.dump(d)+'\n{"soru":"Merhaba","yanıt":"Selam"}')
        stats=self.op(m,'screen')
        self.assertEqual(stats['tools']['arac']['atla'],1)
        self.assertEqual(stats['counts']['gecti'],2)
        result=self.op(m,'screen_filter',key='cagrisiz',reportId=stats['id'])
        self.assertEqual(result['filter']['count'],1)
        self.assertEqual(doku.api(dict(cmd='page',id=m['id']))['rows'][0]['r'],1)

    def test_screen_opus_limits(self):
        q='Bir ceketin fiyatı 295,00 TL. Ceket %5 indirimli satılıyor ve indirimli fiyata %10 KDV ekleniyor. Son fiyat nedir?'
        check=doku.on_eleme.hesap.check
        self.assertEqual(check(q,'308.27')[0],'incele')
        self.assertEqual(check(q,'308,28')[0],'gecti')
        self.assertEqual(check(q,'312')[0],'ayir')
        q='Ada, tanesi 14 TL olan 5 defter ve birkaç kalem alıyor. Ada 100 TL ile ödeme yapıyor. Ada ne kadar para üstü alır?'
        self.assertEqual(check(q,'Defterlerin tutarı 5 × 14 = 60 TL.')[0],'ayir')
        self.assertEqual(check(q,'30 TL')[0],'incele')
        q=("Metindeki bilgileri name (metin), age (tam sayı), city (metin), occupation (metin) ve languages "
           "alanlarına çıkar. Yalnızca JSON yaz. Metin: Ada, Oslo'da yaşayan 30 yaşında bir avukat. Ada şu dilleri konuşuyor: Arabic, Spanish.")
        obj=dict(name='Ada',city='Oslo',age=30,occupation='avukat',languages=['Arabic','Spanish'])
        self.assertEqual(doku.on_eleme.json_answer(q,obj)[0],'gecti')
        obj['age']=31
        self.assertEqual(doku.on_eleme.json_answer(q,obj)[0],'ayir')


    def test_payment_bounds(self):
        pay=doku.on_eleme.odeme
        q='Ada, tanesi 25 TL olan 9 defter ve birkaç kalem alıyor. Ada 200 TL ile ödeme yapıyor. Ada ne kadar para üstü alır?'
        def check(paid,a):
            return pay.check(pay.purchase(q.replace('200 TL',str(paid)+' TL')),a)[0]
        missing='Kalemlerin fiyatı bilinmiyor. Para üstü hesaplanamaz.'
        a='Defterler için 25 TL eksik kalır. Para üstü alınamaz. Kalemlerin fiyatı bilinmiyor.'
        for paid in (200,225):
            self.assertEqual(check(paid,missing),'incele')
            self.assertEqual(check(paid,'5 TL para üstü alır.'),'ayir')
        self.assertEqual(check(200,a),'gecti')
        self.assertEqual(check(200,a.replace('25','26')),'ayir')
        self.assertEqual(check(200,'Defterlerin tutarı 9 × 25 = 220 TL. '+a),'ayir')
        self.assertEqual(check(225,'Tamamı defterlere gider. Para üstü yok. Kalem tutarı bilinmiyor.'),'gecti')
        self.assertEqual(check(250,missing),'gecti')
        self.assertEqual(check(250,'0 TL para üstü alır. '+missing),'incele')
        self.assertIsNone(pay.purchase(q.replace('Ada 200','Ali 200')))
        self.assertIsNone(pay.purchase('Ek bilgi. '+q))

    def test_payment_known_prices(self):
        q='Ali, tanesi 12,80 TL olan 4 bilet ve tanesi 0,96 TL olan 3 atıştırmalık alıyor. Ali ödemeyi 100,00 TL ile yapıyor. Ali ne kadar para üstü alır?'
        def check(q,a):
            return doku.on_eleme.inspect(dict(soru=q,yanıt=a),None,['hesap','odeme'])['kontroller']
        x=check(q,'**Cevap:** 45.92')
        self.assertEqual(list(x),['odeme'])
        self.assertEqual(x['odeme']['fark_kurus'],4592)
        self.assertEqual(x['odeme']['durum'],'gecti')
        self.assertEqual(check(q,'45,93 TL')['odeme']['durum'],'ayir')
        self.assertEqual(check(q.replace('100,00','54,08'),'Para üstü yok.')['odeme']['durum'],'gecti')
        self.assertEqual(check(q.replace('100,00','54,07'),'-0.01')['odeme']['durum'],'ayir')

    def test_payment_and_person_filters(self):
        q='Ada, tanesi 25 TL olan 9 defter ve birkaç kalem alıyor. Ada 200 TL ile ödeme yapıyor. Ada ne kadar para üstü alır?'
        a='Defterler için 25 TL eksik kalır. Para üstü alınamaz. Kalemlerin fiyatı bilinmiyor.'
        rows=[dict(soru=q,yanıt=a),dict(soru=q.replace('200','225'),yanıt=a),
              dict(soru=q.replace('200','250'),yanıt='Belirsiz. Kalem fiyatı bilinmiyor.'),
              dict(soru=q.replace('Ada','Ece'),yanıt=a)]
        m=self.add('\n'.join(map(veri.dump,rows)))
        s=self.op(m,'screen',checks=['odeme','ad_tekrari'])
        self.assertEqual(s['payments'],dict(acik=2,esit=1,kalan=1,eksik_bilgi=4))
        self.assertEqual(s['name_groups'],dict(groups=1,members=2,extra=1))
        for key,n in dict(odeme_acik=2,odeme_esit=1,odeme_kalan=1,odeme_eksik_bilgi=4,ad_tekrari=1,
                          ad_grubu=2,adgrup_1=2,odeme=1).items():
            self.assertEqual(self.op(m,'screen_filter',key=key,reportId=s['id'])['filter']['count'],n)
        s=self.op(m,'screen',scope='selected',ids=[4],checks=['ad_tekrari'])
        self.assertEqual(s['name_groups'],dict(groups=1,members=1,extra=1))
        row=doku.api(dict(cmd='row',id=m['id'],r=4,reportId=s['id']))['eleme']
        self.assertEqual(row['kontroller']['ad_tekrari']['eslesen'],1)

    def test_person_group_boundaries(self):
        row=dict(soru='Ada 4 kitap okuyor. Ada kaç kitap okudu?',yanıt='Ada 4 kitap okudu.')
        other={k:v.replace('Ada','İpek') for k,v in row.items()}
        rows=[row,row,dict(other,yanıt=row['yanıt']),dict(other,context='Ek bilgi'),dict(other,tools=[{}]),
              dict(other,soru=other['soru'].replace('4','3')),dict(other,yanıt='Dört.'),
              dict(messages=[dict(role='system',content='Oku.'),dict(role='user',content=other['soru']),
                             dict(role='assistant',content=other['yanıt'])])]
        rows.extend(dict(soru=str(i),yanıt='Sayı') for i in range(60))
        rows.append(other)
        m=self.add('\n'.join(map(veri.dump,rows)))
        s=self.op(m,'screen',checks=['ad_tekrari','tekrar'])
        self.assertEqual(s['name_groups'],dict(groups=1,members=2,extra=1))
        self.assertEqual(s['tools']['tekrar']['ayir'],1)
        for r,ref in [(1,len(rows)),(len(rows),1)]:
            x=doku.api(dict(cmd='row',id=m['id'],r=r,reportId=s['id']))['eleme']
            self.assertEqual(x['kontroller']['ad_tekrari']['eslesen'],ref)

    def test_operation_groups_and_filters(self):
        def work(a,b,x,y):
            return dict(soru=f'{a} bir işi tek başına {x} günde, {b} ise aynı işi {y} günde bitiriyor. '
                             'İkisi birlikte çalışırsa iş kaç günde biter?',yanıt=f'{a} ve {b} birlikte yapar.')
        rows=[work('Arda','Nil',3,6),work('Ela','Ege',6,3),work('Ali','Buse',3,6),
              # 4 ve 4 de iki gün sürer, ancak girdiler farklı.
              work('Ada','Emre',4,4),
              dict(soru="Fiyatı 600 TL olan bir çanta %25 indirimle satılıyor. İndirimli fiyat kaç TL'dir?",yanıt=450),
              dict(soru="Bir mağaza, etiket fiyatı 600 TL olan mont için %25 indirim yapıyor. Müşteri kasada ne kadar öder?",yanıt='450 TL'),
              dict(soru="500 TL'lik bir üründe %10 indirim uygulanırsa ödenecek tutar ne olur? Adım adım göster.",yanıt='450 TL')]
        m=self.add('\n'.join(map(veri.dump,rows)))
        stats=self.op(m,'screen',checks=['islem_tekrari'])
        g=stats['operation_groups']
        self.assertEqual((g['groups'],g['members'],g['extra']),(2,5,3))
        self.assertEqual(stats['counts'],dict(gecti=4,incele=3,ayir=0,atla=0))
        kinds={v['name']:k for k,v in g['kinds'].items()}
        for key,n in [('islem_tekrari',3),('islem_grubu',5),('islemgrup_1',3),
                      ('islemgrup_5',2),(kinds['Ortak iş'],3),(kinds['İndirim'],2)]:
            result=self.op(m,'screen_filter',key=key,reportId=stats['id'])
            self.assertEqual(result['filter']['count'],n)
        for r,ref in ((1,2),(2,1),(3,1),(5,6),(6,5)):
            entry=doku.api(dict(cmd='row',id=m['id'],r=r,reportId=stats['id']))['eleme']
            item=entry['kontroller']['islem_tekrari']
            self.assertEqual(item['eslesen'],ref)
            self.assertTrue(item['girdiler'])
            self.assertEqual(item['ilk'],r in (1,5))
        partial=self.op(m,'screen',scope='selected',ids=[3],checks=['islem_tekrari'])
        g=partial['operation_groups']
        self.assertEqual((g['groups'],g['members'],g['extra']),(1,1,1))
        self.assertEqual(self.op(m,'screen_filter',key='islemgrup_1',reportId=partial['id'])['filter']['count'],1)
        self.assertNotIn('operation_groups',self.op(m,'screen',checks=['yapi']))
        self.assertEqual(self.row(m,3),rows[2])

    def test_operation_signatures(self):
        import islem_tekrari
        def key(q):
            result=islem_tekrari.signature(dict(soru=q,yanıt='Sonuç'),doku.on_eleme.pair)
            self.assertIsNotNone(result,q)
            return result[0]
        def balls(r,b,g):
            return (f'Bir torbada {r} kırmızı, {b} mavi ve {g} yeşil bilye var. '
                    '(a) Rastgele çekilen bir bilyenin kırmızı olma olasılığı nedir? '
                    '(b) Geri koymadan art arda çekilen iki bilyenin ikisinin de kırmızı olma olasılığı nedir?')
        self.assertEqual(key(balls(3,4,5)),key(balls(3,5,4)))
        self.assertNotEqual(key(balls(3,4,5)),key(balls(4,3,5)))
        self.assertNotEqual(key(balls(3,4,5)),key(balls(3,2,7)))
        self.assertEqual(key('Bir menüde 8 farklı yemek var. (a) 3 farklı yemek kaç farklı şekilde seçilebilir? '
                             '(b) Seçilen 3 yemeğin servis sırası da önemliyse kaç farklı seçenek vardır?'),
                         key('8 sporcunun katıldığı bir yarışta (a) finale kalacak 3 sporcu kaç farklı şekilde belirlenebilir? '
                             '(b) İlk 3 sıra (derece sırası önemli) kaç farklı şekilde oluşabilir?'))
        for a,b in [
            ("42 ve 56 sayılarının EBOB'unu ve EKOK'unu bul.","56 ve 42 sayılarının EBOB ve EKOK'unu bulun."),
            ('x² − 4 = 0 denkleminin köklerini bul.','Şu ikinci dereceden denklemi çöz: x² - 4 = 0'),
            ("Ali'nin yaşı, Ece'nin yaşının 3 katıdır. 5 yıl sonra yaşları toplamı 50 olacaktır. İkisinin bugünkü yaşları kaçtır?",
             "Can'ın yaşı, Ela'nın yaşının 3 katıdır. 5 yıl sonra yaşları toplamı 50 olacaktır. İkisinin bugünkü yaşları kaçtır?"),
            ('Bir kasabanın nüfusu 100 iken 150 oldu. Yüzde kaç arttı?',
             'Bir sitenin ziyaretçi sayısı 100 iken 150 oldu. Yüzde kaç arttı?'),
            ('350 TL; Ada ve Can arasında 2:5 oranında paylaştırılıyor. Her biri kaç TL alır?',
             '350 TL; Ali ve Ayşe arasında 5:2 oranında paylaştırılıyor. Her biri kaç TL alır?'),
            ('3 + 15','15 + 3'),('1/3 + 2/5','2/5 + 1/3'),
            ('Aşağıdaki denklem sistemini çöz:\n2x + 1y = 3\n3x - 2y = 1',
             'Denklem sistemini çözün:\n3x - 2y = 1\n2x + y = 3')]:
            self.assertEqual(key(a),key(b))
        for a,b in [('6 - 4','4 - 6'),('6 ÷ 4','4 ÷ 6'),('6 + 4','6 × 4'),
                    ("Fiyatı 200 TL olan bir çanta %15 indirimle satılıyor. İndirimli fiyat kaç TL'dir?",
                     'Bir ceketin fiyatı 200 TL. Ceket %15 indirimli satılıyor ve indirimli fiyata %20 KDV ekleniyor. Son fiyat nedir?'),
                    ('3 Mart 2025 ile 9 Mart 2025 arasında kaç gün vardır (başlangıç günü sayılmaz, bitiş günü sayılır)?',
                     '3 Mayıs 2025 ile 9 Mayıs 2025 arasında kaç gün vardır (başlangıç günü sayılmaz, bitiş günü sayılır)?'),
                    ('1/2 - 1/4','1/4 - 1/2'),('3 cm kaç m eder?','3 m kaç cm eder?'),
                    ('Bugün günlerden Salı. 3 gün sonra hangi gün olur?','Bugün günlerden Salı. 3 gün önce hangi gündü?'),
                    ('x² + 4x + 3 = 0 denkleminin köklerini bul.','x² - 4x + 3 = 0 denkleminin köklerini bul.'),
                    ('Bugün günlerden Salı. 3 gün sonra hangi gün olur?','Bugün günlerden Cuma. 3 gün sonra hangi gün olur?'),
                    ('Ali bir işi tek başına 5 günde, Ece ise aynı işi 10 günde bitiriyor. İkisi birlikte çalışırsa iş kaç günde biter?',
                     'Bir musluk bir depoyu 5 saatte, başka bir musluk aynı depoyu 10 saatte dolduruyor. İki musluk birlikte açılırsa depo kaç dakikada dolar?')]:
            self.assertNotEqual(key(a),key(b))

    def test_operation_boundaries(self):
        a=dict(soru='3 + 4',yanıt='7')
        b=dict(soru='4 + 3',yanıt='7')
        rows=[a,a,dict(a,yanıt='8'),dict(b,context='özel'),dict(b,tools=[{}]),dict(b,input='başka'),
              dict(messages=[dict(role='system',content='Açıkla'),dict(role='user',content='4 + 3'),
                             dict(role='assistant',content='7')]),
              dict(b,yanıt=''),dict(b,soru='4 + 3 gün sonra?'),dict(b,soru='0 ÷ 0')]
        m=self.add('\n'.join(map(veri.dump,rows)))
        stats=self.op(m,'screen',checks=['islem_tekrari','tekrar','benzer'])
        self.assertEqual(stats['operation_groups']['groups'],0)
        self.assertEqual(stats['tools']['tekrar']['ayir'],1)
        self.assertGreaterEqual(stats['tools']['benzer']['incele'],1)

    def test_solver_report(self):
        q="48 ve 60 sayılarının EBOB'unu ve EKOK'unu bul."
        rows=[dict(category='math_reasoning',soru=q,yanıt='Sonuç: EBOB = 12, EKOK = '+n) for n in ('240','241')]
        rows.append(dict(category='logic_reasoning',soru='Farklı bir bilmece',yanıt='Serbest'))
        m=self.add('\n'.join(json.dumps(r) for r in rows))
        with patch.object(model,'endpoint',side_effect=AssertionError('Model çağrıldı')):
            stats=self.op(m,'screen',checks=['hesap'])
        self.assertEqual(stats['counts'],dict(gecti=1,incele=1,ayir=1,atla=0))
        tag,=[k for k,v in stats['solutions'].items() if v['solved']]
        self.assertEqual(stats['solutions'][tag],dict(name='EBOB ve EKOK',solved=True,total=2,flagged=1))
        view=self.op(m,'screen_filter',reportId=stats['id'],key=tag)
        self.assertEqual(view['filter']['count'],2)
        report=self.op(m,'screen_export',reportId=stats['id'])
        results=[json.loads(x)['kontroller']['hesap'] for x in Path(report['path']).read_text('utf8').splitlines()]
        self.assertEqual(results[0]['beklenen'],results[1]['beklenen'])
        self.assertNotEqual(results[1]['beklenen'],results[1]['okunan'])
        self.assertFalse(results[2]['cozuldu'])
        self.assertEqual(self.row(m,2),rows[1])

    def test_solver_math(self):
        pairs=[
            ('Aşağıdaki denklem sistemini çöz:\n2x + 3y = 7\n1x - 1y = 1','x = 2, y = 1'),
            ('x² - x - 6 = 0 denkleminin köklerini bul.','x = 3, x = -2'),
            ("3,75 litre su, 250 ml'lik bardaklarla kaç bardak eder?",'15 bardak'),
            ('2x + 1 = 6 ise x kaçtır?','x = 2,5'),
            ('28 Şubat 2024 tarihinden 1 Mart 2024 tarihine kadar kaç gün vardır (başlangıç günü hariç, bitiş günü dâhil)?','2 gün'),
            ('Başlangıç saati 23:58 olan bir işlem 0 saat 3 dakika sürüyor. İşlem saat kaçta biter?','00:01 (ertesi gün)'),
            ('Bu dizide sıradaki iki sayı nedir? 3, 6, 5, 8, 7, 10, ...','9, 12')]
        for q,a in pairs:
            with self.subTest(q=q):
                self.assertEqual(cozum.check(q,'Sonuç: '+a)[0],'gecti')
                self.assertNotEqual(cozum.check(q,'Sonuç: '+a+'1')[0],'gecti')
        self.assertEqual(cozum.check('2x + 1 = 6 ise x kaçtır?','x = 2,50')[0],'gecti')
        q='Şu işlemi yap ve sonucu sadeleştir: 1/4 + 3/8'
        self.assertEqual(cozum.check(q,'5/8')[0],'gecti')
        self.assertEqual(cozum.check(q,'10/16')[0],'incele')
        self.assertEqual(cozum.check(q,'5/0')[0],'incele')
        self.assertEqual(cozum.check(q,'Sonuç: 0\nSonuç: 5/8')[0],'incele')
        self.assertFalse(cozum.check('Aşağıdaki denklem sistemini çöz:\n1x + 1y = 7\n2x + 2y = 14','x = 1, y = 6')[2]['cozuldu'])

    def test_solver_reasoning(self):
        q=('Öncüller:\n1. Bütün ressamlar koşucudur.\n2. Bazı şairler ressamdır.\n\nSonuç: Bazı şairler koşucudur.'
           '\n\nBu sonuç öncüllerden mantıksal olarak çıkar mı? Açıkla.')
        self.assertEqual(cozum.check(q,'Evet')[0],'gecti')
        self.assertEqual(cozum.check(q.replace('Sonuç: Bazı','Sonuç: Bütün'),'Evet')[0],'ayir')
        grid=('Ada, Can ve Ela adlı 3 kişinin her biri şu seçeneklerden farklı bir renk seçmiştir: mor, gri, sarı.'
              '\n\nİpuçları:\n1. Ada gri seçmiştir.\n2. Can sarı seçmemiştir.\n\nKim neyi seçmiştir?')
        answer='Can → mor, Ada → gri, Ela → sarı'
        self.assertEqual(cozum.check(grid,answer)[0],'gecti')
        self.assertFalse(cozum.check(grid.replace('Can sarı','Can gri'),answer)[2]['cozuldu'])
        q=('Kural: Elif çalışırsa sınavı geçer.\nBilgi: Elif sınavı geçti.\nÖne sürülen sonuç: Elif çalıştı.\n\n'
           'Bu sonuç, kural ve bilgiden kesin olarak çıkar mı? Akıl yürütme biçimini de belirt.')
        self.assertEqual(cozum.check(q,'Hayır. Bu ardılı onaylama.')[0],'gecti')
        self.assertEqual(cozum.check(q,'Hayır. Bu modus tollens.')[0],'ayir')

    def test_solver_traces(self):
        q=('Boş bir kuyruk (ilk giren ilk çıkar) üzerinde şu işlemler sırayla uygulanıyor: enqueue(8), enqueue(2), '
           'dequeue(), dequeue(). Hangi değerler hangi sırayla çıkarılır ve sonunda yapıda ne kalır?')
        a='Sonuç: çıkarılan değerler sırasıyla: [8, 2]; son içerik: boş.'
        self.assertEqual(cozum.check(q,a)[0],'gecti')
        self.assertNotEqual(cozum.check(q,a.replace('8, 2','2, 8'))[0],'gecti')
        q='[3, 2, 1] listesini kabarcık sıralaması (bubble sort) ile küçükten büyüğe sırala. Her geçişten sonra listeyi göster.'
        a='- 1. geçiş: [2, 1, 3] (2 yer değiştirme)\n- 2. geçiş: [1, 2, 3] (1 yer değiştirme)\nSıralı liste: [1, 2, 3].'
        self.assertEqual(cozum.check(q,a)[0],'gecti')
        self.assertEqual(cozum.check(q,a.replace('2 yer','3 yer'))[0],'incele')
        q="[2, 5, 9] sıralı listesinde 5 değerini ikili arama ile ara ve adımları göster (indisler 0'dan başlar, mid = (lo + hi) // 2)."
        a='- lo = 0, hi = 2, mid = 1: arr[1] = 5\nSonuç: 5, 1 indisinde bulunur; 1 karşılaştırma yapılmıştır.'
        self.assertEqual(cozum.check(q,a)[0],'gecti')
        self.assertEqual(cozum.check(q,a.replace('hi = 2','hi = 3'))[0],'incele')

    def test_solver_python_output(self):
        q='Şu Python programını izleyerek tam çıktısını bul.\n\n```python\ns = "bir iki"\nwords = s.split()\nprint(s[2:4])\n```'
        a='Çıktı:\n```\nr \n```'
        self.assertEqual(cozum.check(q,a)[0],'gecti')
        self.assertEqual(cozum.check(q,a.replace('r ','r'))[0],'ayir')
        unsafe=q.replace('print(s[2:4])','print(s[2:4])\nraise SystemExit()')
        self.assertIsNone(cozum.check(unsafe,a))
        self.assertIsNone(cozum.check(q+'x'*2049,a))
        large=q.split('s = "')[0]+'def f(n):\n    return 1 if n <= 1 else n * f(n - 1)\n\nprint(f(1000000))\n```'
        self.assertFalse(cozum.check(large,'1')[2]['cozuldu'])


    def test_suffix_readings(self):
        check=doku.on_eleme.sayi_eki.check
        valid=("0'dan 1'e 2'ye 3'te 4'ün 5'ten 6'ya 7'yi 8'de 9'a 10'da 11'e 12'ye "
               "20'nin 30'u 40'ta 50'ye 60'tan 70'te 80'den 90'a 100'ün 1000'e "
               "1900'de 1990'lı 1950’lerden 1.000.000'da 1.200.000'den 300.000.000'dan "
               "1985’te 1’inci 2’nci 3'üncü 4'üncü 6'ncı 8'inci 7,65’lik 657’yle 1/2’si 4/8’i "
               "31.12.2023'te 13.00’te 11.00’de 17.30’da 14:30:00'da 23:55'te %75'i -9'a 30,000'den")
        for word in valid.split():
            with self.subTest(word=word):
                self.assertEqual(check({},word,None)[0],'gecti')
        fixes=[("9'e","9'a"),("2'e","2'ye"),("6'e","6'ya"),("7'e","7'ye"),("12'e","12'ye"),
               ("0'de","0'da"),("3'de","3'te"),("4'den","4'ten"),("8'te","8'de"),
               ("1000'nin","1000'in"),("1.000.000'de","1.000.000'da"),("100'uncu","100'üncü"),
               ("1'nci","1'inci"),("2'inci","2'nci"),("4.'üncü","4'üncü"),("19ncu","19'uncu"),
               ("14:00'de","14:00'te"),("13.30'de","13.30'da"),("2/3'de","2/3'te"),
               ("2024’de","2024’te"),("1980’nin","1980’in"),("90'li","90'lı"),
               ("6.sı","6'ncısı"),("2017`de","2017'de"),("70' in","70'in"),("2024te","2024'te"),
               ("1'er","birer"),("4'erli","dörderli"),("2'şer","ikişer"),("100’er","yüzer")]
        for bad,good in fixes:
            with self.subTest(bad=bad):
                result=check({},None,'Örnek '+bad+'.')
                self.assertEqual(result[0],'incele')
                issue,=result[2]['bulgular']
                self.assertEqual((issue['yazilan'],issue['oneri'],issue['konum']),(bad,[good],7))
                self.assertTrue(issue['neden'])
                if "'" in good or '’' in good:
                    self.assertEqual(check({},None,good)[0],'gecti')

    def test_suffix_scope(self):
        check=doku.on_eleme.sayi_eki.check
        for text in ("4a + 2x = 1e-6, 576i, 802.11i, HCG 59e, 3D, 1990s, 40°00′B, 1.Su",
                     "```python\nprint(\"9'e\")\n``` ve `3'de`", "{\"x\":\"3'de\"}",
                     "<tool_call>\n{\"name\":\"2'e\"}\n</tool_call>", "https://example.org/2023'de",
                     "2 de bir sayıdır.", "2023→2024"):
            self.assertIsNone(check({},text,None),text)
        self.assertEqual(check({},"9e böl",None)[0],'incele')
        self.assertEqual(set(check({},None,"2'i")[2]['bulgular'][0]['oneri']),{"2'yi","2'si"})
        self.assertEqual(check({},None,"Deponun 1/6'i")[2]['bulgular'][0]['oneri'],["1/6'sı"])
        self.assertEqual(check({},None,"1/6'yı topla")[0],'gecti')
        self.assertEqual(check({},"6'nın yarısı 3'tür.",None)[2]['denetlenen'],2)

    def test_suffix_alternative_reading(self):
        check=doku.on_eleme.sayi_eki.check
        for name,token,word in [('Silent Hill ',"2'nun",'tu'),('Galactica ','1980’nin','eyti'),
                                ('Hugo 2 in ',"1'da",'van'),('WrestleMania ',"33'de",'tri'),
                                ('$',"6'dı",'dolar'),('₺',"3'ydı",'lira')]:
            with self.subTest(name=name):
                text='Bir örnek '+name+token+'.'
                state,_,detail=check({},text,None)
                self.assertEqual(state,'gecti')
                alt,=detail['istisnalar']
                self.assertEqual((alt['okunus'],alt['konum'],alt['yazilan']),(word,text.index(token)+1,token))
                self.assertEqual(detail['bulgular'],[])
                self.assertEqual(check({},'Sayı '+token,None)[0],'incele')
        for text in ("Silent Hill 2'nin","Galactica 1980’in","Hugo 2 in 1'de","WrestleMania 33'te"):
            self.assertNotIn('istisnalar',check({},text,None)[2])
            self.assertEqual(check({},text,None)[0],'gecti')
        for text in ("Silent Hill 2'nün","Silent Hill 2 'nun","Silent Hill 2nun","Hugo 2 in 1'ta",
                     "Galactica 1980’nu","WrestleMania 33'da","$6'te","$6' dı","Ankara 2023'de",
                     "Silent Hill 2023'de","Silent Hill oyununda 2'nun","xGalactica 1980’nin",
                     "İndirim $6, oran %6'dı.", "Deponun 1/2'i"):
            self.assertEqual(check({},text,None)[0],'incele',text)

    def test_suffix_powers(self):
        check=doku.on_eleme.sayi_eki.check
        for text,expected in [('64ten (altı üssü dörtten)','6⁴ten'),('64ten',"64'ten"),
                              ('64ten (iki üssü altı)',"64'ten"),("6⁴'ten",'6⁴ten'),
                              ("1²'den",'1²den'),('5²’dir','5²dir'),('4²ya','4²ye')]:
            issue,=check({},text,None)[2]['bulgular']
            self.assertEqual(issue['oneri'],[expected])
            self.assertEqual(check({},expected,None)[0],'gecti')

    def test_suffix_exception_filter(self):
        items=[dict(soru="Bağlam:\nSilent Hill 2'nun adı.\nSoru: 9'e mi?",yanıt="Fiyatı $6'dı."),
               dict(soru="Galactica 1980’nin bütçesi?",yanıt="Bilmiyorum."),
               dict(soru="1980’nin bütçesi?",yanıt="Bilmiyorum.")]
        m=self.add('\n'.join(json.dumps(x) for x in items))
        s=self.op(m,'screen',checks=['sayi_eki'])
        self.assertEqual(s['counts'],dict(gecti=1,incele=2,ayir=0,atla=0))
        stats=s['suffixes']
        self.assertEqual((stats['exceptions'],stats['exception_records'],stats['issues'],stats['checked']),(3,2,2,5))
        for key,n in [('ek_istisna',2),('sayi_eki',2),('ek_soru',2),('ek_yanit',0),('ek_baglam',0)]:
            filtered=self.op(m,'screen_filter',reportId=s['id'],key=key)
            self.assertEqual(filtered['filter']['count'],n)
        exp=self.op(m,'screen_export',reportId=s['id'])
        first=json.loads(Path(exp['path']).read_text('utf8').splitlines()[0])['kontroller']['sayi_eki']
        self.assertEqual([x['alan'] for x in first['istisnalar']],['bağlam','yanıt'])
        self.assertEqual(first['bulgular'][0]['yazilan'],"9'e")

    def test_format_context(self):
        tool = '<tools>'+json.dumps([{'description':"objects' values"}])+'</tools>'
        ok = [
            dict(soru='Hangisi?\nA) İlk B) Son',yanıt='Cevap: b) Son'),
            dict(soru='Paragrafı tamamla. Dünya Kupası',yanıt="'nda kazandı."),
            dict(soru='Devamını yaz. Alan (bkz.',yanıt=' bölüm 3) geniştir.'),
            dict(soru='İfadeyi tamamlayın. "Büyük',yanıt=' kent" dedi.'),
            dict(text="Bu 'örnek'le uyumlu."),
            dict(text="Sıcaklık 30 °'dir."),
            dict(text='Boyut 3.5" disket için uygun.'),
            dict(text="1) Başla 2) Bitir"),
            dict(text='„Alıntı“'),dict(text=tool),dict(text='Metin :)'),
            dict(text="Maliyet O(log n)'dir."),dict(text="Formülde s veya s' yazılır."),
        ]
        bad = [
            dict(text='1) Örnek "eksik'),dict(text="1) Sonuç 2 + 3)"),
            dict(text='İşlem (2 + 3'),dict(text="Bu 'örnek'le [bitmedi."),
            dict(text='Dedi ki "19" ve "bitti'),dict(text=tool+' (bozuk'),
            dict(text='1) Giriş',diger='(eksik'),dict(text="Şirket Inc.'in adı."),
            dict(soru='Anlat. Dünya Kupası',yanıt="'nda kazandı."),
            dict(soru='Devamını yaz. Dünya Kupası',yanıt="'nda kazandı. ["),
            dict(text="1) Young’ ın deneyi"),dict(text="Bir (açıklama)'da hata."),
            dict(text='Toplam 2 + 3)'),dict(text='1) Tamam 2) Soru 3) ['),
            dict(text='„ilk’e“'),dict(text="Metinde 'ısı 100'e kadar"),
        ]
        m=self.add('\n'.join(json.dumps(x) for x in ok+bad))
        self.assertEqual(m['issues'],len(bad))
        s=self.op(m,'screen',checks=['bicim'])
        self.assertEqual(s['formatting']['exception_records'],len(ok))
        for key,n in [('bicim_istisna',len(ok)),('bicim',len(bad))]:
            self.assertEqual(self.op(m,'screen_filter',reportId=s['id'],key=key)['filter']['count'],n)
        exp=self.op(m,'screen_export',reportId=s['id'])
        for i,line in enumerate(Path(exp['path']).read_text('utf8').splitlines()):
            check=json.loads(line)['kontroller']['bicim']
            self.assertEqual(check['durum'],'gecti' if i<len(ok) else 'incele', (ok+bad)[i])
            self.assertEqual(bool(check.get('istisnalar')),i<len(ok))

    def test_format_embedded_content(self):
        call='<tool_call>'+veri.dump(dict(name='tara',arguments={'s':'(()'}))+'</tool_call>'
        quoted='Şu diziyi tara: "(()"'
        code='```python\nprint(")")\n```'
        inline='Örnek: `r"("`'
        tools='<tools>'+veri.dump([dict(function=dict(name='tara',description="Find the character '"))])+'</tools>'
        ok=[dict(soru=quoted,yanıt=call),dict(text="Sözlükte 'anahtar2'nin değeri."),
            dict(text="Yarın ${yer}'da buluşuruz."),dict(text="[[1, 2], [3, 4]]'deki öğe."),
            dict(text='Konum 40° 42\' 51" kuzey.'),dict(text="Yol 'C:\\test\\' olarak ayarlı."),
            dict(text=inline),dict(soru='Yaz.',yanıt=code)]
        bad=[dict(soru=quoted,yanıt=call+' Şuna bak ['),
             dict(soru=quoted,yanıt=call.replace('(()','()')),
             dict(soru=quoted,yanıt=call.replace('tara','')),
             dict(soru=quoted,yanıt=call.replace('}}','}')),
             dict(text=tools),dict(text=inline+' (eksik'),dict(text='Örnek: `r"(" +`'),
             dict(soru='Yaz.',yanıt=code+' (eksik'),dict(soru='Yaz.',yanıt=code.replace('print(', 'print['))]
        # Dizge içindeki parantez, eksik parantezi salt sayımda dengeleyebilir.
        broken=dict(soru='Yaz.',yanıt=code.replace('print(', 'print(('))
        self.assertEqual(doku.on_eleme.inspect(broken,None,['bicim','python'])['durum'],'incele')
        m=self.add('\n'.join(map(veri.dump,ok+bad)))
        self.assertEqual(m['issues'],len(bad))
        s=self.op(m,'screen',checks=['bicim'])
        self.assertEqual(s['counts'],dict(gecti=len(ok),incele=len(bad),ayir=0,atla=0))
        with contextlib.closing(veri.connect(m['id'])) as c:
            for r,err,state in c.execute('SELECT r,err,state FROM rows JOIN eleme USING(r)'):
                self.assertEqual(bool(err),r>len(ok),(ok+bad)[r-1])
                self.assertEqual(state,'incele' if err else 'gecti')

    def test_context_old_copy_edit_and_undo(self):
        first={'text':'1) Başlık'}
        m=self.add(veri.dump(first)+'\n{"text":"["}\n{bozuk')
        def issues(m):
            return self.op(m,'filter',rules=[dict(op='issues')])['filter']['count']
        self.assertEqual(issues(m),2)
        with contextlib.closing(veri.connect(m['id'])) as c,c:
            old=veri.meta(c)
            old.pop('context_checked')
            old['issues']=3
            veri.put(c,'meta',old)
            c.execute('UPDATE rows SET err=? WHERE r=1',(veri.raw_issue(first),))
        self.assertEqual(issues(m),3)
        self.op(m,'screen',checks=['bicim'])
        m=doku.api(dict(cmd='meta',id=m['id']))
        self.assertFalse(m.get('filter'))
        self.assertEqual((m['issues'],m['broken'],issues(m)),(2,1,2))
        self.assertEqual(self.row(m),first)
        m=self.op(m,op='edit',scope='selected',ids=[1],body=veri.dump(dict(text='1) Başlık [')))['meta']
        self.assertEqual((m['issues'],issues(m)),(3,3))
        m=self.op(m,op='undo')['meta']
        self.assertEqual((m['issues'],issues(m)),(2,2))
        self.assertEqual(self.row(m),first)

    def test_prime_proof(self):
        q='37 sayısının asal olduğunu bölenlerini kontrol ederek göster.'
        a=('6² < 37 < 7² olduğundan 37 bileşik olsaydı 6 veya daha küçük bir asal böleni olurdu.\n\n'
           'Denenmesi gereken asal sayılar 2, 3 ve 5. Bu sayılara bölündüğünde kalanlar sırasıyla '
           '1, 1 ve 2. Hiçbir kalan sıfır olmadığı için 37 asaldır.')
        self.assertEqual(cozum.check(q,a)[0],'gecti')
        reverse=a.replace('2, 3 ve 5','5, 3 ve 2').replace('1, 1 ve 2','2, 1 ve 1')
        self.assertEqual(cozum.check(q,reverse.replace('²','^2'))[0],'gecti')
        for before,after in [('6²','5²'),('7²','8²'),('37 bileşik','31 bileşik'),('6 veya','5 veya'),
                             ('2, 3 ve 5','2 ve 3'),('2, 3 ve 5','2, 3 ve 3'),('3 ve 5','3 ve 4'),
                             ('1, 1 ve 2','1 ve 1'),('1, 1 ve 2','1, 2 ve 1')]:
            self.assertEqual(cozum.check(q,a.replace(before,after))[0],'incele',after)
        self.assertEqual(cozum.check(q,'37 asaldır.')[0],'incele')
        self.assertEqual(cozum.check(q,a.replace('asaldır','asal değildir'))[0],'ayir')
        self.assertEqual(cozum.check(q,a.replace('37 asaldır','31 asaldır'))[0],'ayir')
        for n in ('4','49','77'):
            other=q.replace('37',n)
            self.assertEqual(cozum.check(other,n+' asaldır.')[0],'ayir')
            self.assertEqual(cozum.check(other,n+' asal değildir.')[0],'incele')
        for n in ('0','1','100000001'):
            self.assertFalse(cozum.check(q.replace('37',n),a)[2]['cozuldu'])

    def test_suffix_report(self):
        example={'messages':[dict(role='system',content="3'de"),dict(role='user',content="Bağlam:\n2023'de.\n\nSoru: 6'e mi?"),
                             dict(role='assistant',content="2'e ve 6'e böl."),dict(role='user',content="7'ye mi?"),
                             dict(role='assistant',content="9'e böl."),dict(role='tool',content="2'e")]}
        m=self.add('\n'.join(json.dumps(x) for x in [example,dict(soru="5'te",yanıt="1'de"),dict(soru="Soru",yanıt="Yanıt")]))
        s=self.op(m,'screen',checks=['sayi_eki'])
        self.assertEqual(s['version'],'3.15')
        self.assertEqual(s['counts'],dict(gecti=1,incele=1,ayir=0,atla=1))
        self.assertEqual(s['suffixes']['issues'],5)
        self.assertEqual(s['suffixes']['checked'],8)
        self.assertEqual(s['suffixes']['fields']['ek_yanit'],dict(name='yanıt',issues=3,records=1))
        for key in ['sayi_eki','ek_yanit','ek_baglam','ek_soru']:
            filtered=self.op(m,'screen_filter',reportId=s['id'],key=key)
            self.assertEqual(filtered['filter']['count'],1)
        exp=self.op(m,'screen_export',reportId=s['id'])
        row=json.loads(Path(exp['path']).read_text('utf8').splitlines()[0])
        issues=row['kontroller']['sayi_eki']['bulgular']
        self.assertEqual([x['ileti'] for x in issues],[2,2,3,3,5])
        self.assertEqual([x['alan'] for x in issues],['bağlam','soru','yanıt','yanıt','yanıt'])
        self.assertEqual(self.row(m),example)
        old=self.op(m,'screen',checks=['yapi'])
        self.assertNotIn('suffixes',old)
        self.assertEqual(old['counts']['gecti'],3)


    def test_units_and_named_answers(self):
        examples=[
            ("Ada'nın 10,00 TL birikimi var ve her hafta 4,50 TL ekliyor. Kaç tam hafta sonra Ada'nın en az 20,00 TL parası olur?",
             '3 hafta','3 gün'),
            ('28 Şubat 2024 ile 1 Mart 2024 arasında kaç gün vardır (başlangıç günü sayılmaz, bitiş günü sayılır)?',
             '2 gün','1 gün'),
            ('Bir ebeveyn 45 yaşında. 5 yıl sonra ebeveynin yaşı, çocuğunun o zamanki yaşının 2 katı olacak. Çocuk şimdi kaç yaşında?',
             '20 yaşında','20 hafta'),
            ('Bir musluk bir depoyu 10 saatte, başka bir musluk aynı depoyu 8 saatte dolduruyor. İki musluk birlikte açılırsa depo kaç dakikada dolar?',
             '800/3 dakika','800/3 saat'),
            ('Ada önce 60 km yolu 60 km/sa hızla, ardından 60 km yolu 30 km/sa hızla gidiyor. Tüm yolculuğun ortalama hızı kaç km/sa olur?',
             '40 km/sa','45 km/sa'),
            ("18 ve 24 sayılarının EBOB ve EKOK'unu bulun.",
             'EBOB = 6, EKOK = 72','EBOB = 72, EKOK = 6'),
            ('"Ali ve Ece" ifadesinde kaç kelime ve boşluklar hariç kaç karakter vardır?',
             '3 kelime, boşluklar hariç 8 karakter','3 kelime, boşluklar hariç 10 karakter'),
            ('3 kişilik bir tarifte 300 g un ve 80 g şeker kullanılıyor. 7 kişi için kaç gram un ve şeker gerekir?',
             '700 g un ve 560/3 g şeker','700 g şeker ve 560/3 g un')]
        for question,yes,no in examples:
            with self.subTest(q=question):
                good=doku.on_eleme.hesap.check(question,'Açıklama.\n\n**Cevap:** '+yes)
                self.assertEqual(good[0],'gecti')
                self.assertEqual(good[2]['okunan'],yes)
                self.assertNotEqual(doku.on_eleme.hesap.check(question,no)[0],'gecti')
                self.assertEqual(doku.on_eleme.hesap.check(question,'**Cevap:** '+no+'\n**Cevap:** '+yes)[0],'incele')
        check=doku.on_eleme.hesap.check
        self.assertEqual(check(examples[5][0],'6, 72')[0],'gecti')
        self.assertEqual(check(examples[7][0],'700 g un ve 560/0 g şeker')[0],'incele')
        q=examples[4][0].replace('ardından 60','ardından 30')
        self.assertEqual(check(q,'45 km/sa')[0],'gecti')
        self.assertEqual(check(q,'Hızların basit ortalaması değildir.\n**Cevap:** 45 km/sa')[0],'ayir')

    def test_explicit_rounding(self):
        check=doku.on_eleme.hesap.check
        up=' Tam yarım kuruşu yukarı yuvarlayın.'
        tax='Bir ceketin fiyatı 885,00 TL. Ceket %5 indirimli satılıyor ve indirimli fiyata %10 KDV ekleniyor. Son fiyat nedir?'
        interest='Yıllık %5 bileşik faiz veren bir hesaba 1000,00 TL yatırıyorsunuz. 3 yıl sonra hesapta ne kadar para olur? Kuruşa yuvarlayın.'
        for q,exact,right,wrong in [(tax,'924,825','924,83','924.82'),(interest,'1157,625','1157,63','1157.62')]:
            self.assertEqual(check(q+up,right+' TL')[0],'gecti')
            self.assertEqual(check(q+up,wrong+' TL')[0],'ayir')
            self.assertEqual(check(q+up,exact+' TL')[0],'ayir')
            self.assertEqual(check(q+up,right+' USD')[0],'incele')
        self.assertEqual(check(tax,'924,825 TL')[0],'gecti')
        q=tax+' Sonucu en yakın kuruşa yuvarlayın.'
        self.assertNotEqual(check(q,'924,825 TL')[0],'gecti')
        self.assertEqual(check(q,'924.83 TL')[0],'gecti')

    def test_static_python_validation(self):
        q=('Her defasında bir adım ilerleyen 2 elemanlı bir pencereyle hareketli ortalamaları hesaplayan '
           '\x60average(values)\x60 adlı bir Python fonksiyonu yazın. Ortalamaları liste olarak döndürün. '
           'Listede 2 elemandan az değer varsa boş liste döndürün.')
        code="""def average(values):
    if len(values)<2:
        return []
    window = sum(values[:2])
    result = [window / 2]
    for i in range(2, len(values)):
        window += values[i] - values[i - 2]
        result.append(window / 2)
    return result"""
        tests="""assert average([1]*2) == [1.0]
assert average([]) == []
assert len(average(list(range(10)))) == 10 - 2 + 1
assert abs(average(list(range(10)))[0] - sum(range(2))/2) < 1e-9"""
        fence=chr(96)*3
        def block(src):
            return fence+'python\n'+src+'\n'+fence
        a=block(code)+'\nÖrnek testler\n'+block(tests)
        good=cozum.check(q,a)
        self.assertEqual(good[0],'gecti')
        self.assertEqual(good[2]['test_sayisi'],4)
        self.assertFalse(good[2]['calistirildi'])
        wrong=[a.replace('values[i - 2]','values[i - 1]'),a.replace('== [1.0]','== [2.0]'),
               a.replace('return result','return []'),a.replace('def average','def other'),
               a.replace('def average','@classmethod\ndef average'),a.replace('def average','import os\ndef average'),
               a.replace('assert average([])','print("extra")\nassert average([])'),
               a.replace('window =','window = '+('+'*1000)),a+block('pass'),a+'x',a[:-1],block(code)]
        with patch('builtins.exec',side_effect=AssertionError('Kod yürütüldü')):
            for sample in wrong:
                self.assertEqual(cozum.check(q,sample)[0],'incele')
                self.assertEqual(doku.on_eleme.python_answer(sample,q)[0],'incele')
            self.assertEqual(cozum.check(q,a)[0],'gecti')
        m=self.add('\n'.join(veri.dump(dict(soru=q,yanıt=t)) for t in [a,wrong[0]]))
        for tools in (['python'],['hesap'],['hesap','python']):
            self.assertEqual(self.op(m,'screen',checks=tools)['counts']['incele'],1)

    def test_conversation_results_and_filter(self):
        def record(*texts):
            msgs=[dict(role='system',content='Türkçe yanıtla.')]
            msgs.extend(dict(role=('user','assistant')[i%2],content=t) for i,t in enumerate(texts))
            return dict(messages=msgs,category='math_reasoning',num_turns=len(texts)//2)
        root=['2 + 3','5','Nasıl hesapladın?', '2 + 3 = 5 olur.']
        rows=[record(*root,'9 - 2','7','Tekrar açıklar mısın?','9 − 2 = 7.'),
              record('2 + 3','4',*root[2:],'9 - 2','7'),
              record(*root[:3],'2 + 3 = 4.','9 - 2','7'),
              record(*root,'9 - 2','7',*root[2:]),
              record(*root[:3],'Elbette.'),
              record(*root[:2],'Yeni soru, alanı nasıl bulurum?',root[-1]),
              record(*root[:2],'Şimdi farklı bir sayı düşün.','5')]
        m=self.add('\n'.join(map(veri.dump,rows)))
        s=self.op(m,'screen',checks=['hesap','yapi'])
        self.assertEqual(s['counts'],dict(gecti=1,incele=5,ayir=1,atla=0))
        self.assertEqual(s['dialogs']['records'],7)
        self.assertEqual(s['dialogs']['flagged'],6)
        def info(i):
            return doku.api(dict(cmd='row',id=m['id'],r=i,reportId=s['id']))['eleme']['kontroller']['hesap']
        self.assertEqual([t.get('dayanak') for t in info(1)['turlar']],[None,1,None,3])
        self.assertEqual(info(2)['turlar'][0]['durum'],'ayir')
        self.assertEqual(info(3)['turlar'][1]['durum'],'incele')
        self.assertEqual(self.op(m,'screen_filter',key='diyalog',reportId=s['id'])['filter']['count'],7)
        self.assertEqual(self.row(m),rows[0])
        export=self.op(m,'screen_export',reportId=s['id'])
        first=json.loads(Path(export['path']).read_text('utf8').splitlines()[0])
        self.assertEqual(first['kontroller']['hesap'],info(1))

    def test_conversation_context_and_order(self):
        def row(*texts):
            return dict(messages=[dict(role=('user','assistant')[i%2],content=t)
                                  for i,t in enumerate(texts)])
        def inspect(d,tool):
            return doku.on_eleme.inspect(d,None,[tool])['durum']
        ctx='Bağlam:\nKöyde 43 hane var.\nSoru: Kaç hane var?'
        self.assertEqual(inspect(row(ctx,'43','Tekrar söyler misin?','44 hane.'),'baglam'),'incele')
        self.assertEqual(inspect(row(ctx,'44',ctx,'43'),'baglam'),'incele')
        self.assertEqual(inspect(row(ctx,'43',ctx.replace('43','12'),'12'),'baglam'),'gecti')
        self.assertEqual(inspect(row('Yalnızca JSON yaz.','{','Peki?','Evet.'),'json'),'incele')
        bad='python\nx =\n'
        self.assertEqual(inspect(row('Kod',chr(96)*3+bad+chr(96)*3,'Peki?','Evet.'),'python'),'incele')
        d=row('3 + 4','7','Nasıl?','3 + 4 = 7')
        self.assertEqual(inspect(dict(d,num_turns=1),'yapi'),'incele')
        d['messages'].pop(1)
        self.assertEqual(inspect(d,'hesap'),'incele')
        self.assertEqual(inspect(d,'yapi'),'incele')
        self.assertEqual(inspect(row(*(['4 + 1','5']*65)),'hesap'),'incele')

    def test_conversation_changed_inputs(self):
        def state(q,a,follow,reply):
            d=dict(messages=[dict(role=r,content=t) for r,t in zip(
                ['user','assistant']*2,(q,a,follow,reply))])
            return doku.on_eleme.inspect(d,None,['hesap'])['durum']
        first='600 TL; Ada ve Can arasında 1:2 oranında paylaştırılıyor. Her biri kaç TL alır?'
        answer='Ada 200 TL, Can 400 TL alır.'
        ask='İsimler Nil ve Can, oran da 3:1 olsaydı nasıl olurdu?'
        self.assertEqual(state(first,answer,ask,'Nil 450 TL, Can 150 TL alır. Toplam 600 TL.'),'gecti')
        self.assertEqual(state(first,answer,ask,'Can 450 TL, Nil 150 TL alır. Toplam 600 TL.'),'incele')
        first='Bir kasabanın nüfusu 800 iken 600 oldu. Yüzde kaç azaldı?'
        answer='%25 azalış olmuştur.'
        ask='Neden 800’e böldük?'
        self.assertEqual(state(first,answer,ask,'Başlangıç 800. Azalış 200 / 800 = 0,25 yani %25.'),'gecti')
        self.assertEqual(state(first,answer,ask,'Başlangıç 800. Azalış 200 / 800 = 0,25 yani %20.'),'incele')
        self.assertEqual(state(first,answer,'Başlangıç 600 olsaydı ne olurdu?',
                               'Başlangıç 800. Azalış 200 / 800 = 0,25 yani %25.'),'incele')

    def test_conversation_operation_root(self):
        rows=[dict(soru='9 + 7',yanıt='16'),
              dict(messages=[dict(role=r,content=t) for r,t in zip(['user','assistant']*2,
                   ('7 + 9','16','Nasıl buldun?','7 + 9 = 16.'))])]
        m=self.add('\n'.join(map(veri.dump,rows)))
        s=self.op(m,'screen',checks=['hesap','islem_tekrari'])
        self.assertEqual(s['operation_groups']['groups'],1)
        self.assertEqual(s['tools']['hesap']['gecti'],2)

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

    def test_order_independent_similarity_with_dense_buckets(self):
        import benzer
        import random
        # Her sorunun bütün küçük imzaları çakışsa da eşik üstündeki
        # çift, yüzlerce şablonun arasından bulunmalı.
        stem='Aşağıdaki bilgilerden hareketle sırayla her bir koşulu denetleyip gerekçesiyle sonucu yazın. '
        answer='Önce verilen koşulları tek tek karşılaştırdım ve kalan seçeneği doğruladım. '
        data=[dict(soru=stem+str(i)+' kutu var.',yanıt=answer+'Kutu sayısı '+str(i)) for i in range(110)]
        data.extend([dict(soru=stem+'Mavi kalem hangi masadadır'+end,yanıt=answer+'İkinci masada.')
                     for end in (' acaba?', ' acaba ki?', ' acaba ya?')])
        def links(order):
            rows=[(i+1,veri.dump(dict(data[j],id=str(i))),None) for i,j in enumerate(order)]
            with patch.object(benzer,'features',return_value=[1,2]):
                found=benzer.build(iter(rows),doku.on_eleme.pair,lambda *args:None,len(rows))
            return {(order[i-1],order[h['eslesen']-1],h['benzerlik'])
                    for i,(state,reason,detail) in found.items() if state=='incele'
                    for h in detail.get('eslesmeler',[])}
        seq=list(range(len(data)))
        reference=links(seq)
        self.assertEqual(len(reference),3)
        self.assertEqual(reference,links(seq[::-1]))
        random.Random(42).shuffle(seq)
        self.assertEqual(reference,links(seq))

    def test_context_and_answer_permutations(self):
        import benzer
        import itertools
        data=[dict(soru='Nerede?',yanıt=a,context=c) for a,c in
              [('Ankara','Kayıt A'),('İzmir','Kayıt A'),('Bursa','Kayıt B')]]
        def links(sequence):
            rows=[(i+1,veri.dump(data[j]),None) for i,j in enumerate(sequence)]
            found=benzer.build(iter(rows),doku.on_eleme.pair,lambda *args:None,len(rows))
            return {(sequence[i-1],sequence[d['eslesen']-1],d['tur']) for i,(_,_,d) in found.items()}
        expected=links([0,1,2])
        self.assertIn('cevap',{k for _,_,k in expected})
        self.assertIn('cift',{k for _,_,k in expected})
        for order in itertools.permutations(range(3)):
            self.assertEqual(links(order),expected)

    def test_changed_quantities_and_reject_new_conditions(self):
        from diyalog import check
        pairs=[('Manavdan 2 kg elma, kilosu 30 TL. 4 kg da muz, kilosu 20 TL. Toplam?',
                'Elma 2 × 30 = 60 TL. Muz 4 × 20 = 80 TL. Toplam 140 TL.'),
               ('Muzu 4 değil 2,5 kg alacağım.',
                'Elma 60 TL. Muz 2,5 × 20 = 50 TL. Toplam 110 TL.'),
               ('Elma kilosu 30 değil 35 oldu.',
                'Elma 2 × 35 = 70 TL. 2,5 kg muz 50 TL. Toplam 120 TL.')]
        saved=pairs.copy()
        self.assertEqual(check(pairs,True)[0],'gecti')
        for i,slot,old,new in [(0,1,'×','÷'),(0,0,'30','31'),(1,1,'2,5','3,5'),
                               (2,1,'120','125'),(2,1,'TL','kg'),(2,0,'35','35 ama 5 TL indirim de var')]:
            modified=pairs.copy()
            msg=list(pairs[i])
            msg[slot]=msg[slot].replace(old,new)
            modified[i]=tuple(msg)
            report=check(modified,True)
            self.assertEqual(report[0],'incele')
            self.assertEqual(report[2]['turlar'][i]['durum'],'incele')
            self.assertTrue(all(t['durum']=='atla' for t in report[2]['turlar'][i+1:]))
        self.assertEqual(saved,pairs)

    def test_query_filter_without_sql_execution(self):
        from diyalog import check
        pairs=[("kisiler adında bir tablom var. Sütunları ad, il ve tarih. Son sütun tarih türünde ve boş değer yok. İzmir'deki kayıtlar için SQL?",
                "```sql\nSELECT ad, il, tarih FROM kisiler WHERE il = 'İzmir';\n```"),
               ("Yanlış, Bursa'dakiler lazım.", "```sql\nSELECT ad, il, tarih FROM kisiler WHERE il = 'Bursa';\n```"),
               ('En yeni en üstte sıralansın.', "```sql\nSELECT ad, il, tarih FROM kisiler WHERE il = 'Bursa' ORDER BY tarih DESC;\n```")]
        with patch('sqlite3.connect',side_effect=AssertionError('SQL yürütülmemeli')):
            self.assertEqual(check(pairs,True)[0],'gecti')
            for value in ['ASC','DESC; SELECT 1','DESC --','DESC LIMIT 1']:
                changed=(pairs[-1][0],pairs[-1][1].replace('DESC',value))
                self.assertEqual(check(pairs[:-1]+[changed],True)[0],'incele')

    def test_static_longest_word(self):
        from cozum.kelime_kodu import verify
        src='''```python
def en_uzun_kelime(kelimeler):
    return max(kelimeler, key=len, default=None)

print(en_uzun_kelime(["kitap","çiçek"]))  # kitap
```'''
        with patch('builtins.exec',side_effect=AssertionError('Kod yürütülmemeli')):
            self.assertIn('kitap',verify(src,False))
            for old,new in [('max','min'),('# kitap','# çiçek'),('None','0'),
                            ('def ','import os\ndef '),('print','eval'),('len','str')]:
                with self.assertRaises((ValueError,SyntaxError)):
                    verify(src.replace(old,new),False)


if __name__=='__main__':
    unittest.main(verbosity=2)
