"""İsteğe bağlı yük deneyi. python -X utf8 tests/yuk.py 2000000"""
import ctypes
import os
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
n=int(sys.argv[1]) if len(sys.argv)>1 else 2000000

def peak():
    if os.name=='nt':
        class Counters(ctypes.Structure):
            _fields_ = [('size',ctypes.c_ulong),('faults',ctypes.c_ulong),('peak',ctypes.c_size_t),
                        ('rest',ctypes.c_size_t*9)]
        info=Counters()
        info.size=ctypes.sizeof(info)
        if ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),
                                                   ctypes.byref(info),info.size):
            return round(info.peak/1048576,1)
    return 'n/a'

def step(msg):
    global t
    print(msg,round(time.perf_counter()-t,3),'s  tepe çalışma kümesi',peak(),'MiB',flush=True)
    t=time.perf_counter()

with tempfile.TemporaryDirectory() as folder:
    t=time.perf_counter()
    os.environ['DOKU_HOME']=folder
    import doku,veri
    path=Path(folder)/'yuk.jsonl'
    with path.open('w',encoding='utf8') as f:
        for i in range(n):
            f.write('{"id":%d,"alan":"Türkçe örnek metin","puan":%d}\n'%(i+1,i%100))
    step('Üretim '+str(path.stat().st_size))
    def run(**p):
        return doku.work(dict(id='0123456789abcdef',job='bench',**p),lambda *a:None)
    m=run(action='import',name=path.name,source=path,format='jsonl')
    assert m['count']==n
    step('İçe aktarma '+str(n))
    data=doku.api(dict(cmd='page',id=m['id'],start=n-50,size=50))
    assert data['rows'][-1]['data']['id']==n
    step('Son 50')
    m=run(action='filter',rev=m['rev'],rules=[dict(op='gte',field='puan',term='99')])
    assert m['filter']['count']==n//100
    step('Puan filtresi')
    out=run(action='mutate',op='replace',scope='filter',filterId=m['filter']['id'],field='alan',
            term='örnek',replacement='yeni',rev=m['rev'])
    assert out['changed']==n//100
    step('Toplu değişiklik '+str(out['changed']))
    run(action='mutate',op='undo',rev=out['meta']['rev'])
    step('Geri alma')
    result=run(action='export',format='json',rev=3)
    step('JSON yazma')
    with open(result['path'],encoding='utf8') as f:
        assert sum(1 for _ in veri.json_records(f))==n
    step('JSON okuma')
