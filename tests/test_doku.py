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
            self.assertEqual(second['puan_model'],88)
            self.assertIn('1. kayıt',second['puan_model_detay']['kriterler']['ozgunluk']['gerekce'])
            self.assertEqual(self.op(m,**opts)['changed'],0)
            self.assertNotIn('puan_model_detay',fake.call_args.args[1][1]['content'])
        rule = dict(field='puan_model_detay.kriterler.ozgunluk.puan',op='gte',term='5')
        self.assertEqual(self.op(m,'filter',rules=[rule])['filter']['count'],1)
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
        self.assertEqual((res['rejected'],res['broken'],res['scored']),(3,1,3))
        m = res['meta']
        self.assertEqual(m['broken'],1)
        self.assertNotIn('puan',self.row(m,4))
        for n in (1,2,3):
            self.assertEqual(self.row(m,n)['puan'],0)
            self.assertTrue(self.row(m,n)['puan_detay']['elendi'])
        self.assertEqual(self.row(m,1)['puan_detay']['kriterler']['dogruluk']['puan'],0)
        self.assertEqual(self.row(m,3)['puan_detay']['ham_toplam'],93)
        self.assertEqual(self.op(m,'filter',rules=[dict(op='eq',field='puan_detay.elendi',term='true')])['filter']['count'],3)

    def test_quality_scope_and_atomicity(self):
        m = self.add('{"soru":"A","yanıt":"B","gizli":"C"}\n{"soru":"A","yanıt":"B"}\n{"metin":"farklı"}')
        opts = dict(op='ai',task='score',fields=['soru','yanıt'],target='notum')
        with patch.object(model,'endpoint',side_effect=[dict(content=veri.dump(assessment())),dict(content='{"value":77}')]):
            with self.assertRaisesRegex(ValueError,'Kayıt 2'):
                self.op(m,**opts)
        self.assertNotIn('notum',self.row(m,1))
        with patch.object(model,'endpoint',return_value=dict(content=veri.dump(assessment()))) as fake:
            preview = self.op(m,**opts,scope='selected',ids=[2,3],preview=True)
            self.assertEqual(preview['examples'][0]['report']['toplam'],88)
            res = self.op(m,**opts,scope='selected',ids=[2,3])
            self.assertEqual((res['scored'],res['missing']),(1,1))
            self.assertEqual(self.row(m,2)['notum'],88)
            self.assertEqual(json.loads(fake.call_args.args[1][1]['content']),dict(soru='A',yanıt='B'))
        self.assertNotIn('notum',self.row(m,1))

    def test_quality_filtered_preview_and_skip(self):
        m = self.add('{"q":1}\n{"q":2}\n{"q":2}\n{"q":3}')
        m = self.op(m,'filter',rules=[dict(op='row',term='3-4')])
        opts = dict(op='ai',task='score',scope='filter',filterId=m['filter']['id'])
        with patch.object(model,'endpoint',return_value=dict(content=veri.dump(assessment()))) as fake:
            preview = self.op(m,**opts,preview=True)
            self.assertEqual(preview['examples'][0]['r'],3)
            self.assertEqual(preview['examples'][0]['report']['toplam'],88)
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
        s=self.op(m,'screen',checks=['bicim'])
        self.assertEqual(s['formatting']['exception_records'],len(ok))
        for key,n in [('bicim_istisna',len(ok)),('bicim',len(bad))]:
            self.assertEqual(self.op(m,'screen_filter',reportId=s['id'],key=key)['filter']['count'],n)
        exp=self.op(m,'screen_export',reportId=s['id'])
        for i,line in enumerate(Path(exp['path']).read_text('utf8').splitlines()):
            check=json.loads(line)['kontroller']['bicim']
            self.assertEqual(check['durum'],'gecti' if i<len(ok) else 'incele', (ok+bad)[i])
            self.assertEqual(bool(check.get('istisnalar')),i<len(ok))

    def test_suffix_report(self):
        example={'messages':[dict(role='system',content="3'de"),dict(role='user',content="Bağlam:\n2023'de.\n\nSoru: 6'e mi?"),
                             dict(role='assistant',content="2'e ve 6'e böl."),dict(role='user',content="7'ye mi?"),
                             dict(role='assistant',content="9'e böl."),dict(role='tool',content="2'e")]}
        m=self.add('\n'.join(json.dumps(x) for x in [example,dict(soru="5'te",yanıt="1'de"),dict(soru="Soru",yanıt="Yanıt")]))
        s=self.op(m,'screen',checks=['sayi_eki'])
        self.assertEqual(s['version'],'3.7')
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
