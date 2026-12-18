;(() => {
'use strict'
const $=s=>document.querySelector(s), $$=s=>Array.from(document.querySelectorAll(s))
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const fmt=n=>Number(n).toLocaleString('tr-TR')
const j=x=>JSON.stringify(x,null,2), val=id=>$('#'+id)?.value??'', on=id=>!!$('#'+id)?.checked
const apiHeaders={'X-Doku':$('meta[name=doku]').content}
const modal=$('#modal'), busy=$('#busy'), sel=new Set()
const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms))
const saved=(k,f)=>{try{return JSON.parse(localStorage.getItem(k))??f}catch{return f}}
const save=(k,v)=>localStorage.setItem(k,JSON.stringify(v))
let checks={},states={},rubric=[], reportKeys=[], m=null, data={}, files=[], output='', start=0, size=saved('size',50), mode='grid', hidden=[], config=saved('model',{kind:'openai',url:'http://127.0.0.1:1234',name:''}), sessionKey='', uploadFile=null, currentJob, timer, editId, editValue, editorMode, lastPage=0
const btn=(act,label,icon='',cls='',attr='')=>`<button type="button" data-act="${act}" class="${cls}" ${attr}>${icon?ic(icon,16):''}${esc(label)}</button>`
const icon=(act,name,title,attr='')=>btn(act,'',name,'icon ghost',`title="${esc(title)}" aria-label="${esc(title)}" ${attr}`)
const opt=(arr,v)=>arr.map(a=>{const [k,t]=Array.isArray(a)?a:[a,a];return `<option value="${esc(k)}" ${String(v)===String(k)?'selected':''}>${esc(t)}</option>`}).join('')
const select=(id,title,arr,v,attr='')=>`<label>${esc(title)}<select id="${id}" ${attr}>${opt(arr,v)}</select></label>`
const input=(id,title,v='',placeholder='',attr='')=>`<label>${esc(title)}<input id="${id}" value="${esc(v)}" placeholder="${esc(placeholder)}" ${attr}></label>`
const area=(id,title,v='',rows=4,mono=false)=>`<label>${esc(title)}<textarea id="${id}" rows="${rows}" class="${mono?'mono':''}" spellcheck="false">\n${esc(v)}</textarea></label>`
const check=(id,t,checked=false)=>`<label class="check"><input id="${id}" type="checkbox" ${checked?'checked':''}>${esc(t)}</label>`
const field=(title='Alan yolu',v='',id='field',ph='Tüm alanlar')=>input(id,title,v,ph,'list="paths" autocomplete="off"')
const note=t=>`<div class="note">${t}</div>`
const help=t=>`<div class="help">${t}</div>`
const two=(a,b)=>`<div class="two">${a+b}</div>`
const buttons=(act,text,preview=false,name='check')=>btn('close','Vazgeç','','ghost')+(preview?btn('preview','Önizle','search'):'')+btn(act,text,name,'primary')
const keys=m=>m.columns.map(k=>k==='\\e'?'':k.replace(/\\(.)/g,'$1'))
const paths=()=>Object.keys(m?.fields||{})
const nameFor=k=>k===''?'\\e':k.replace(/[\\.\[\]]/g,'\\$&')
const modelInfo=()=>({...config,key:sessionKey})
const current=()=>({id:m?.id,rev:m?.rev})
const scope=()=>({scope:val('scope')||'all',filterId:m?.filter?.id,ids:[...sel]})
const scopeUI=()=>select('scope','Kapsam',[...(sel.size?[['selected','Seçili kayıtlar · '+fmt(sel.size)]]:[]),...(m.filter?[['filter','Filtre sonuçları · '+fmt(m.filter.count)]]:[]),['all','Tüm kayıtlar · '+fmt(m.count)]])
const pathHelp=()=>help('İç içe alan örnekleri <code>messages[].content</code> ve <code>messages[0].content</code>.')
function toast(t){clearTimeout(timer);$('#toast').textContent=t;$('#toast').className='show';timer=setTimeout(()=>$('#toast').className='',4300)}
function error(ex){const t=ex.message||String(ex);if(modal.open){$('#error').textContent=t}else toast(t)}
function dialog(title,ico,html,footer='',wide=false){
 modal.className=wide?'wide':''
 modal.innerHTML=`<div class="dhead"><span class="tile">${ic(ico)}</span><h2>${esc(title)}</h2>${icon('close','close','Kapat','autofocus')}</div><div class="content">${html}<div id="result"></div></div><div id="error" class="error" role="alert"></div><div class="dfoot">${footer||btn('close','Kapat')}</div>`
 if(!modal.open)modal.showModal()
}
function result(html){$('#result').innerHTML=html;$('#result').scrollIntoView({block:'nearest'})}
function close(){modal.close()}
async function api(cmd,p={}){
 const res=await fetch('/api',{method:'POST',headers:{...apiHeaders,'Content-Type':'application/json'},body:JSON.stringify({cmd,...p})})
 const a=await res.json()
 if(!res.ok)throw Error(a.error)
 return a
}
function status(label='İşlem başlıyor…'){
 busy.innerHTML=`<div class="flex"><span class="tile">${ic('layers')}</span><h2 id="jobLabel">${esc(label)}</h2></div><progress max="100"></progress><div class="line"><span class="muted grow" id="jobCount"></span>${btn('cancel','İptal et')}</div>`
 if(!busy.open)busy.showModal()
}
function progress({label,done,total,pct}){
 $('#jobLabel').textContent=label
 $('#jobCount').textContent=fmt(done)+(total?' / '+fmt(total):' kayıt')
 if(total||pct!=null)$('progress').value=pct??(100*done/total)
}
busy.oncancel=e=>e.preventDefault()
async function job(action,p={},resume=null){
 status()
 try{
  currentJob=resume||(await api('start',{...current(),action,...p})).job
  while(true){
   await sleep(230)
   const info=await api('status',{job:currentJob})
   if(info.finished){
    if(info.error)throw Error(info.error)
    return info.result
   }
   if(info.progress)progress(info.progress)
  }
 }finally{busy.close();currentJob=null}
}
async function catalog(){
 const info=await api('list')
 files=info.files;output=info.out;rubric=info.rubric||[];checks=info.checks;states=info.states
 return info.active
}
async function load(id,reset=true){
 await catalog()
 const file=files.find(f=>f.id===id)||files[0]
 if(reset){sel.clear();start=0;$('#query').value=''}
 m=file?await api('meta',{id:file.id}):null
 reportKeys=m?keys(m).filter(k=>k.endsWith('_detay')&&m.fields[nameFor(k)+'.kriterler.dogruluk.puan']).map(k=>k.slice(0,-6)):[]
 if(m){
  save('current',m.id)
  hidden=saved('hidden'+m.id,[])
  $('#paths').innerHTML=opt(paths())
  $('#names').innerHTML=opt(keys(m))
  $('#query').value=m.filter?.rules?.length===1&&m.filter.rules[0].op==='contains'&&!m.filter.rules[0].field?m.filter.rules[0].term:''
 }
 renderMeta()
 await page()
}
function renderMeta(){
 $('#files').innerHTML=files.map(f=>`<button data-act="load" data-id="${f.id}" class="${f.id===m?.id?'current':''}" title="${esc(f.name)}">${ic(['json','jsonl','ndjson'].includes(f.format)?'json':'file',16)}<span>${esc(f.name)}</span></button>`).join('')
 $('#undo').disabled=!m?.undo
 $('#undo').title=m?.undo?'Son değişikliği geri al · '+fmt(m.undo.changed)+' kayıt':'Geri alınabilecek işlem yok'
 $('#badge').textContent=m?.issues?fmt(m.issues):''
 $('#heading').innerHTML=m?`<h1 class="ellipsis" title="${esc(m.name)}">${esc(m.name)}</h1><span class="pill">${esc(m.format.toUpperCase())}</span>${m.demo?'<span class="sample">Örnek veri</span>':''}${icon('info','more','Dosya ayrıntıları')}`:'<h1>Veri tablosu</h1>'
 $('#metrics').innerHTML=[['layers','Toplam kayıt',m?.count,'info'],['columns','Alan sayısı',m?.columns.length,'fields'],['warn','Dosya uyarısı',m?.issues,'quality'],['select','Seçili kayıt',sel.size,'selection']].map(([ico,title,n,act],i)=>`<div class="metric m${i}" data-act="${act}" role="button" tabindex="0"><span class="tile">${ic(ico,22)}</span><div><small>${title}</small><strong ${i===3?'id="selectedCount"':''}>${fmt(n||0)}</strong></div></div>`).join('')
}
function context(){
 $('#selectedCount').textContent=fmt(sel.size)
 $('#filter').classList.toggle('active',!!m?.filter)
 $('#context').innerHTML=(m?.filter?btn(m.filter.eleme?'screen':'filter',fmt(m.filter.count)+' eşleşme · '+(m.filter.eleme||m.filter.rules.length+' koşul'),'filter','tinted')+btn('clear','Filtreyi kaldır','close'):'')+(sel.size?`<span class="grow"></span>${btn('ai',fmt(sel.size)+' kaydı işle','ai','ai')}${btn('compare','Karşılaştır','compare')}${btn('delete','Sil','trash','danger')}${icon('deselect','close','Seçimi temizle')}`:'')
 const boxes=$$('#grid input[data-r]')
 for(const box of boxes){
  box.checked=sel.has(+box.dataset.r)
  box.closest('tr').classList.toggle('chosen',box.checked)
 }
 const all=$('#selectPage')
 if(all){
  const n=boxes.filter(b=>b.checked).length
  all.indeterminate=n>0&&n<boxes.length;all.checked=n===boxes.length
 }
}
async function page(offset=start){
 const req=++lastPage
 const d=m?await api('page',{id:m.id,start:offset,size,visible:keys(m).filter(k=>!hidden.includes(k)).slice(0,120)}):{total:0,rows:[],start:0}
 if(req!==lastPage)return
 if(m&&(d.rev!==m.rev||d.reportId!==(m.eleme?.id??null)))return load(m.id)
 data=d;start=d.start
 render()
}
const isScore=k=>/^(puan|score|quality|kalite)$/i.test(k)
const isCat=k=>/^(kategori|category|type|tür|etiket|dil|role|durum|language|task_type)$/i.test(k)
function cell(k,v,r){
 if(v!=null&&k.endsWith('_detay')&&reportKeys.includes(k.slice(0,-6))){
  return btn('showReport','Puan ve gerekçe','chart','q-button tinted','data-r="'+r+'" data-key="'+esc(k.slice(0,-6))+'"')
 }
 if(v==null||v==='')return '<span class="muted">—</span>'
 const t=typeof v==='object'?JSON.stringify(v):String(v)
 if((isScore(k)||reportKeys.includes(k))&&typeof v==='number'&&v>=0&&v<=100)return `<span class="score"><span class="bar"><i style="width:${v}%;background:${v>=85?'#22ae85':v>=70?'#e5a539':'#ed7764'}"></i></span>${v}</span>`
 if(isCat(k)){
  const palette=['Bilim','Teknoloji','Kültür','Doğa','Tarih','Müzik']
  const idx=palette.includes(t)?palette.indexOf(t):[...t].reduce((n,c)=>n+c.charCodeAt(0),0)%6
  return `<span class="chip c${idx}">${esc(t)}</span>`
 }
 return esc(t)
}
function jsoncolor(s){
 return esc(s).replace(/(&quot;.*?&quot;)(:)?/g,(_,str,key)=>`<span class="${key?'key':'str'}">${str}</span>${key||''}`)
}
function render(){
 const {rows,total}=data
 for(const k of ['grid','code'])$('button[data-act="'+k+'"]').classList.toggle('active',mode===k)
 const cols=mode==='grid'&&m?keys(m).filter(k=>!hidden.includes(k)):[]
 const columns=cols.slice(0,120).map(k=>{
  const v=rows.find(x=>Object.hasOwn(x.data,k))?.data[k]
  const width=k==='id'?98:isCat(k)?130:(isScore(k)||reportKeys.includes(k))?112:typeof v==='number'?114:0
  return {k,width,ico:isCat(k)?'tag':typeof v==='number'||k==='id'?'hash':typeof v==='object'?'json':'text'}
 })
 const screenHead=m?.eleme?'<th style="width:165px">'+btn('screen','Ön eleme','select')+'</th>':''
 const min=(m?.eleme?165:0)+columns.reduce((n,c)=>n+(c.width||175),m?.max>99999?179:142)
 const head=columns.length?columns.map(({k,width,ico})=>`<th ${width?'style="width:'+width+'px"':''}><button data-act="column" data-key="${esc(k)}" title="${esc(k)} · Alan işlemleri">${ic(ico,15)}<span class="ellipsis">${esc(k||'(boş)')}</span>${ic('down',12)}</button></th>`).join(''):'<th>JSON</th>'
 $('#grid').innerHTML=rows.length?`<table style="min-width:${Math.max(min,460)}px"><thead><tr><th class="sel" style="width:44px"><input type="checkbox" id="selectPage" title="Bu sayfayı seç" aria-label="Bu sayfayı seç"></th><th class="num" style="width:${m.max>99999?94:m.max>999?74:51}px">#</th>${screenHead}${head}<th style="width:47px"></th></tr></thead><tbody>${rows.map(row=>`<tr data-row="${row.r}"><td class="sel"><input type="checkbox" data-r="${row.r}" aria-label="${row.r}. kaydı seç"></td><td class="num">${row.err?' <span class="warn" title="'+esc(row.err)+'">'+ic('warn',12)+fmt(row.r)+'</span>':fmt(row.r)}</td>${screenCell(row)}${columns.length?columns.map(({k})=>`<td class="${k==='id'?'code':''}">${cell(k,Object.hasOwn(row.data,k)?row.data[k]:null,row.r)}</td>`).join(''):`<td class="jsonline">${jsoncolor(row.raw)}</td>`}<td class="sel">${btn('edit','','edit','cellbtn',`title="Kayıt ${row.r} · düzenle" data-r="${row.r}"`)}</td></tr>`).join('')}</tbody></table>`:`<div class="empty">${ic(m?.filter?'search':'folder',34)}<h2>${m?.filter?'Eşleşen kayıt yok':'Henüz kayıt yok'}</h2>${m?.filter?btn('clear','Filtreyi kaldır'):btn('import','Dosya aç','plus','primary')}</div>`
 $('#grid').scrollTop=0
 const pages=Math.max(1,Math.ceil(total/size)),pos=Math.floor(start/size)+1
 const nav=(act,ico,title,disabled)=>icon(act,ico,title,disabled?'disabled':'')
 $('#pager').innerHTML=`<span>${total?fmt(start+1)+'–'+fmt(start+rows.length)+' / ':''}${fmt(total)} kayıt</span><span class="grow"></span><span class="caption">Sayfa başına</span><select id="size" aria-label="Sayfa başına">${opt([15,25,50,100],size)}</select>${nav('first','first','İlk sayfa',pos===1)}${nav('prev','left','Önceki sayfa',pos===1)}<input id="goto" type="number" min="1" max="${pages}" value="${pos}" title="Sayfa numarasını yazıp Enter tuşuna basın"><span>/ ${fmt(pages)}</span>${nav('next','right','Sonraki sayfa',pos===pages)}${nav('last','last','Son sayfa',pos===pages)}`
 context()
}

const formats=['jsonl','json','txt','md','csv','tsv','ndjson','markdown']
function openFile(file=null){
 uploadFile=null
 dialog('Dosya aç','open',`<label class="drop">${ic('upload',30)}<strong id="fileName">Dosya seçin veya buraya bırakın</strong><small>JSONL, JSON, TXT, MD, CSV, TSV, NDJSON</small><input id="file" type="file" accept="${formats.map(f=>'.'+f).join(',')}"></label>${input('source','Veya bilgisayardaki tam dosya yolu','','C:\\Veriler\\egitim.jsonl')}${two(select('format','Dosya biçimi',formats.map(x=>[x,x.toUpperCase()])),select('encoding','Metin kodlaması',[['utf-8-sig','UTF-8'],['utf-16','UTF-16 (BOM)'],['cp1254','Windows-1254'],['iso8859-9','ISO-8859-9']]))}<div id="split" hidden>${select('mode','Her kayıt için',[['line','Bir satır'],['paragraph','Bir paragraf'],['heading','Bir Markdown bölümü'],['full','Tüm dosya']])}</div>${note('Kaynak dosya değişmez. Çalışma kopyası yerel diskte saklanır. Büyük dosyalarda tam yolu girmek geçici yükleme kopyasını önler.') }`,buttons('ingest','Dosyayı aç',false,'open'))
 if(file)pickFile(file)
}
function detect(name){
 const ext=name.trim().replaceAll('"','').split('.').pop().toLowerCase()
 if(formats.includes(ext))$('#format').value=ext
 $('#split').hidden=!['txt','md','markdown'].includes(val('format'))
 $('#mode').value=['md','markdown'].includes(val('format'))?'heading':'line'
}
function pickFile(f){if(!f)return;uploadFile=f;$('#source').value='';$('#fileName').textContent=f.name;detect(f.name)}
let xhr
function upload(file){
 return new Promise((ok,no)=>{
  xhr=new XMLHttpRequest()
  xhr.open('POST','/upload');xhr.setRequestHeader('X-Doku',apiHeaders['X-Doku'])
  xhr.upload.onprogress=e=>{if(e.lengthComputable)progress({done:Math.round(e.loaded/1048576),total:Math.ceil(e.total/1048576),label:'Yerel diske kopyalanıyor · MiB'})}
  xhr.onload=()=>{try{const r=JSON.parse(xhr.responseText);r.upload?ok(r.upload):no(Error(r.error))}catch{no(Error('Yükleme tamamlanamadı.'))}}
  xhr.onerror=xhr.onabort=()=>no(Error('Yükleme durduruldu.'))
  xhr.send(file)
 })
}
async function ingest(){
 const p={source:val('source'),format:val('format'),mode:val('mode'),encoding:val('encoding')}
 if(!p.source.trim()){
  if(!uploadFile)throw Error('Bir dosya seçin veya tam yolunu girin.')
  status('Yükleniyor')
  try{p.upload=await upload(uploadFile);p.name=uploadFile.name}finally{busy.close();xhr=null}
 }
 const info=await job('import',p)
 close();uploadFile=null
 await load(info.id)
 toast(fmt(info.count)+' kayıt açıldı'+(info.issues?' · '+fmt(info.issues)+' dosya uyarısı':''))
}
function info(){
 dialog('Dosya ayrıntıları','file',`<h3>${esc(m.name)}</h3>${note(`${fmt(m.count)} kayıt · ${fmt(m.columns.length)} ana alan · ${fmt(paths().length)} alan yolu<br>Kaynak boyutu ${fmt(m.size)} bayt<br>Son değişiklik ${new Date(m.updated*1000).toLocaleString('tr-TR')}`)}${help('Çalışma kopyası kapatıp açtığınızda korunur. Kopyayı silmek kaynak dosyayı ve dışa aktarılan dosyaları etkilemez.') }`,btn('forget','Çalışma kopyasını sil','trash','danger')+btn('close','Kapat'))
}
function showView(){
 dialog('Görünüm ayarları','settings',help('Tabloda ilk 120 görünür alan gösterilir. Alan gizlemek veriyi değiştirmez.')+`<div class="rowlist">${keys(m).map((k,i)=>`<div class="item">${check('col'+i,k,!hidden.includes(k))}</div>`).join('')}</div>`+btn('togglecols','Tümünü göster / gizle'),buttons('viewSave','Uygula'))
}
async function edit(r){
 editId=r
 const row=r?await api('row',{id:m.id,r}):null
 const bad=row?.err?.startsWith('JSON ·')
 const body=row?row.body:JSON.stringify(Object.fromEntries(keys(m).map(k=>[k,''])))
 editValue=JSON.parse(body)
 const exact=unsafeNumbers(editValue)
 editorMode=bad||exact||!editValue||Array.isArray(editValue)||typeof editValue!=='object'||Object.keys(editValue).length>50||body.length>200000?'json':'form'
 dialog(r?'Kayıt #'+fmt(r):'Kayıt ekle','edit',(row?.err?note('<span class="warn">'+esc(row.err)+'</span>'):'')+`<div class="line">${btn('form','Alanlar','columns','','id="asForm"')}${btn('raw','JSON','code','','id="asJson"')}<span class="grow"></span>${btn('copy','Kopyala','copy','ghost')}</div><div class="stack" id="editor"></div>`,(r?btn('removeRow','Sil','trash','danger')+'<span class="grow"></span>':'')+buttons('saveRow','Kaydet'),true)
 fillEditor(bad?editValue._raw:exact?body:null)
 if(exact)$('#asForm').disabled=true
}
function unsafeNumbers(x){
 if(typeof x==='number')return Number.isInteger(x)&&!Number.isSafeInteger(x)
 return !!x&&typeof x==='object'&&Object.values(x).some(unsafeNumbers)
}
function isChat(k,v){
 return k==='messages'&&Array.isArray(v)&&v.length>0&&v.length<=100&&v.every(msg=>msg&&typeof msg.role==='string'&&typeof msg.content==='string')
}
function fillEditor(raw=null){
 $('#asForm').classList.toggle('active',editorMode==='form')
 $('#asJson').classList.toggle('active',editorMode==='json')
 $('#editor').innerHTML=editorMode==='json'?area('body','JSON',raw??j(editValue),15,true):Object.entries(editValue).map(([k,v],i)=>{
  if(isChat(k,v))return '<h3>Mesajlar · '+v.length+'</h3>'+v.map((msg,t)=>`<div class="bubble"><div class="flex"><b>#${t+1}</b>${input('role'+t,'Rol',msg.role)}</div>${area('content'+t,'İçerik',msg.content,Math.min(10,Math.max(2,Math.ceil(msg.content.length/75))))}</div>`).join('')+help('Diğer mesaj özellikleri korunur. Tüm yapıyı JSON görünümünden düzenleyebilirsiniz.')
  const str=typeof v==='string',s=str?v:j(v)
  return area('v'+i,k+(str?'':' · JSON'),s,Math.min(12,Math.max(2,s.split('\n').length,Math.ceil(s.length/80))),!str)
 }).join('')||help('Alan eklemek için JSON görünümüne geçin.')
}
function getBody(){
 if(editorMode==='json')return val('body')
 return '{'+Object.keys(editValue).map((k,i)=>{
  const v=editValue[k]
  const s=isChat(k,v)?JSON.stringify(v.map((msg,t)=>({...msg,role:val('role'+t),content:val('content'+t)}))):typeof v==='string'?JSON.stringify(val('v'+i)):val('v'+i)
  return JSON.stringify(k)+':'+s
 }).join(',')+'}'
}
function switchEditor(which){
 if(which===editorMode)return
 const x=JSON.parse(getBody())
 if(unsafeNumbers(x))throw Error('Büyük tamsayıların hassasiyetini korumak için mevcut görünümde kaydedin.')
 if(which==='form'&&(!x||typeof x!=='object'||Array.isArray(x)||Object.keys(x).length>200))throw Error('Bu kayıt JSON görünümünde düzenlenebilir.')
 editValue=x;editorMode=which;fillEditor()
}
const ops=[['contains','İçerir'],['excludes','İçermez'],['eq','Tam eşittir'],['blank','Boş veya eksik'],['missing','Alan yok'],['filled','Dolu'],['gte','≥ En az'],['lte','≤ En fazla'],['gt','> Büyük'],['lt','< Küçük'],['row','Kayıt no / aralık'],['issues','Sorunlu kayıt'],['broken','Bozuk JSON']]
function addRule(rule={}){
 const div=document.createElement('div');div.className='stack'
 div.innerHTML=`<div class="rule"><label>Alan<input class="rf" list="paths" placeholder="Tüm alanlar" value="${esc(rule.field)}"></label><label>Koşul<select class="ro">${opt(ops,rule.op)}</select></label><label>Değer<input class="rt" value="${esc(rule.term)}"></label>${icon('minusRule','trash','Koşulu kaldır')}</div><div class="flex wrap">${[['regex','Regex'],['case','Büyük/küçük harf'],['whole','Tam sözcük']].map(([key,t])=>`<label class="check"><input type="checkbox" class="${key}" ${rule[key]?'checked':''}>${t}</label>`).join('')}</div>`
 $('#rules').append(div);ruleState(div)
}
function ruleState(div){
 const op=div.querySelector('.ro').value
 div.querySelector('.rt').disabled=['missing','filled','blank','issues','broken'].includes(op)
 div.querySelector('.rf').disabled=['issues','broken','row'].includes(op)
 div.querySelector('.wrap').hidden=!['contains','excludes','eq'].includes(op)
}
function filter(rule){
 dialog('Gelişmiş arama','filter',select('join','Eşleştirme',[['and','Tüm koşullar (VE)'],['or','En az bir koşul (VEYA)']],m.filter?.join)+'<div id="rules" class="stack"></div>'+btn('plusRule','Koşul ekle','plus')+pathHelp()+help('Regex ile düzenli ifadeler kullanabilirsiniz. Kayıt aralığı için 100-500 yazın. Arama tüm çalışma kopyasında yapılır.'),btn('clear','Filtreyi kaldır','','ghost')+btn('applyFilter','Sonuçları göster','search','primary'),true)
 for(const t of rule?[rule]:m.filter?.rules.length?m.filter.rules:[{term:val('query')}])addRule(t)
}
function getRules(){
 return $$('#rules>.stack').map(d=>{
  const q=s=>d.querySelector('.'+s)
  return {op:q('ro').value,field:q('rf').value,term:q('rt').value,regex:q('regex').checked,case:q('case').checked,whole:q('whole').checked}
 })
}
async function search(rules,join='and'){
 await job('filter',{rules,join})
 close();await load(m.id)
}
function replace(k=''){
 dialog('Bul ve değiştir','replace',scopeUI()+field('Aranacak alan',k)+two(area('term','Bul',val('query'),3),area('replacement','Şununla değiştir','',3))+`<div class="flex wrap">${check('regex','Regex')}${check('case','Büyük/küçük harf')}${check('whole','Tam sözcük')}</div>`+help('Metin değerlerinin tüm eşleşmeleri değiştirilir. Regex grupları için \\1, \\2 kullanın. Boş hedef eşleşmeyi siler. Bozuk JSON kayıtları atlanır.'),buttons('apply','Tümünü değiştir',true,'replace'),true)
 modal.dataset.op='replace'
}
function fieldList(){
 $('#allFields').innerHTML=paths().filter(k=>k.toLocaleLowerCase('tr').includes(val('findField').toLocaleLowerCase('tr'))).map(k=>{
  const [n,rows,filled]=m.fields[k]
  return `<div class="item"><span><b>${esc(k)}</b><br><small>${fmt(rows)} kayıt · ${fmt(filled)} dolu · ${fmt(n-filled)} boş · ${fmt(m.count-rows)} eksik</small></span>${btn('freq','Say','chart','',`data-path="${esc(k)}"`)}${btn('fieldEdit','Düzenle','edit','',`data-path="${esc(k)}"`)}</div>`
 }).join('')||'<div class="item">Alan yok</div>'
}
function fields(){
 dialog('Alan yönetimi','columns',`<div class="line"><h3>${fmt(m.columns.length)} ana alan · ${fmt(paths().length)} alan yolu</h3><span class="grow"></span>${btn('number','Sıralı ad ver','hash')}${btn('fill','Alan doldur','plus')}</div>${input('findField','Alanlarda ara','','Alan yolu')}<div class="rowlist" id="allFields"></div>${pathHelp()}${help('Sayılar tüm kayıtları kapsar. “Say” ile kapsam seçip benzersiz değerleri ve sıklıkları inceleyin.') }`,'',true)
 fieldList()
}
function fieldEdit(k='',action='rename'){
 const choices=[['rename','Alanı yeniden adlandır'],['move','Alan sırasını değiştir'],['number','Sıralı ad veya numara ver'],['fill','Boş alanları doldur'],['drop','Alanı kaldır']]
 dialog('Alanı düzenle','columns',two(scopeUI(),select('operation','İşlem',choices,action))+field('Alan yolu',k,'field','Alan seçin veya yazın')+'<div id="options" class="stack"></div>'+pathHelp(),buttons('apply','Uygula',true))
 editOptions()
}
function editOptions(){
 const op=val('operation');modal.dataset.op=op
 $('#options').innerHTML={
  rename:input('target','Yeni anahtar adı')+help('Aynı adlı bir alan varsa işlem durur.'),
  drop:note('Belirtilen alan, değeriyle birlikte kaldırılır.'),
  move:two(input('target','Referans anahtar','','Örn. yanıt','list="names"'),select('after','Konum',[[0,'Önüne'],[1,'Arkasına']]))+help('Aynı nesnede bulunan iki anahtarın sırasını düzenler.'),
  number:two(input('prefix','Ön ek','TR-'),input('suffix','Son ek'))+`<div class="three">${input('start','Başlangıç',1,'','type="number"')}${input('step','Artış',1,'','type="number"')}${input('pad','Basamak',5,'','type="number" min="0" max="30"')}</div>`+check('numeric','Sayı olarak yaz (ekleri ve basamak ayarını yoksay)')+help('Kayıt sırasına göre numara verir. Örneğin TR-00001, TR-00002. Eksik alanlar eklenir.'),
  fill:area('value','Yeni değer')+check('typed','JSON değeri olarak yorumla')+help('Boş metin, null, boş dizi veya nesne ve eksik alanlar doldurulur.')
 }[op]
}
function frequency(k){
 dialog('Alan istatistikleri','chart',field('Alan yolu',k)+scopeUI(),buttons('count','Değerleri say',false,'chart'))
}
async function count(){
 const r=await job('frequency',{...scope(),field:val('field')})
 result(note(`<strong>${fmt(r.distinct)} benzersiz değer</strong> · ${fmt(r.count)} toplam · ${fmt(r.empty)} boş · ${fmt(r.missing)} eksik kayıt`)+'<h3>En sık görülen 50 değer</h3><div class="rowlist">'+r.top.map(([v,n])=>`<div class="item"><span>${esc(v)}</span><b>${fmt(n)}</b></div>`).join('')+'</div>')
}
function scoreTarget(){
 const latest=reportKeys.at(-1)
 if(latest)return latest
 const names=keys(m)
 const available=k=>!names.includes(k)&&!names.includes(k+'_detay')
 if(available('puan'))return 'puan'
 let k='puan_model'
 for(let i=2;!available(k);i++)k='puan_model_'+i
 return k
}
function limits(){
 return '<div class="q-limits">'+rubric.map(({label,maximum,description})=>`<div title="${esc(description)}"><span>${esc(label)}</span><b>${maximum}</b></div>`).join('')+'</div>'
}
/* Doku v3.15 · Çevrimdışı ön eleme */
function screenCell(row){
 if(!m.eleme)return ''
 const label=states[row.state]
 return '<td class="screen-col">'+(label?btn('screenRow',label,'','screen-tag '+row.state,
  `data-r="${row.r}" title="Kayıt ${row.r} · Ön eleme gerekçeleri"`):'<span class="muted">—</span>')+'</td>'
}
function screening(){
 const old=m.eleme
 const options=Object.entries(checks).map(([k,[name,hint]])=>
  `<label class="screen-choice"><input type="checkbox" id="check-${k}" ${!old||!Object.hasOwn(old.tools,k)||old.checks.includes(k)?'checked':''}><span>${esc(name)}<small>${esc(hint)}</small></span></label>`).join('')
 dialog('Ön eleme denetimleri','select',
  `<div class="line"><h3>Türk Veri İşleme Dokusu · v3.15</h3><span class="grow"></span><span class="pill">Model gerekmez</span></div>`+
  help('Yalnızca bu bilgisayarda çalışır. Veri setindeki kod ve araçlar çalıştırılmaz. Kayıtlar ve puanlar değişmez.')+
  scopeUI()+`<div class="screen-options">${options}</div>`+
  help('Her taramada bozuk JSON satırları işaretlenir. '+(old?'Yeni tarama son raporun yerini alır. ':'')+'Anlamsal doğruluk için daha sonra yerel modelle puanlayabilirsiniz.'),
  (old?btn('screen','Son rapora dön','left'):btn('close','Vazgeç','','ghost'))+btn('runScreen','Ön elemeyi başlat','select','primary'),true)
}
async function runScreen(){
 const chosen=Object.keys(checks).filter(k=>on('check-'+k))
 if(!chosen.length)throw Error('En az bir araç seçin.')
 await job('screen',{...scope(),checks:chosen})
 await load(m.id,false)
 screenSummary()
}
function solutionGroups(s){
 const groups=Object.entries(s.solutions||{})
 if(!groups.length)return ''
 const solved=groups.filter(([,x])=>x.solved)
 const count=solved.reduce((n,[,x])=>n+x.total,0)
 const missing=groups.reduce((n,[,x])=>n+x.total,0)-count
 const rows=groups.sort(([,a],[,b])=>a.solved-b.solved||a.name.localeCompare(b.name,'tr')).map(([key,x])=>
  `<div class="screen-stat"><span>${esc(x.name)}</span>${btn('screenFilter',fmt(x.total),'filter','q-button tinted',
   'data-key="'+esc(key)+'" title="'+esc(x.name)+' kayıtlarını göster"')}<span>${fmt(x.flagged)}</span></div>`).join('')
 const title=`${fmt(count)} soru çözüldü · ${fmt(solved.length)} çözüm şablonu`+(missing?' · '+fmt(missing)+' çözülemedi':'')
 return `<details class="q-source solution-groups"><summary>${title}</summary>`+
  help('Kayıt sayısına tıklayarak şablonu filtreleyin. Sonuçlar sorudan hesaplanır. Serbest açıklamaların tamamı denetlenmez. Python kodu çalıştırılmaz.')+
  `<div class="screen-stats"><div class="screen-stat"><span>Şablon</span><span>Kayıt</span><span>İşaretli</span></div>${rows}</div></details>`
}
function repairGroups(s){
 const groups=Object.entries(s.json_repairs?.groups||{}).filter(([,g])=>g.total)
 if(!groups.length)return ''
 const n=groups.reduce((total,[,g])=>total+g.total,0)
 const rows=groups.map(([key,g])=>
  `<div class="screen-stat"><span>${esc(g.name)}</span>${btn('screenFilter',fmt(g.total),'filter','q-button tinted',
    'data-key="'+esc(key)+'" title="'+esc(g.name)+' kayıtlarını göster"')}<span>${fmt(g.passed)}</span></div>`).join('')
 return `<details class="q-source solution-groups"><summary>${fmt(n)} JSON onarımı · ${fmt(s.json_repairs.items)} açıklama maddesi doğrulandı</summary>`+
  `<div class="screen-stats"><div class="screen-stat"><span>İstenen biçim</span><span>Kayıt</span><span>Geçti</span></div>${rows}</div>`+
  help('Kayıt sayısıyla filtreleyin. Kayıt ayrıntısında girdiden çıkarılan onarım türlerini görebilirsiniz.')+'</details>'
}
function suffixGroups(s){
 const x=s.suffixes
 if(!x?.checked)return ''
 const rows=Object.entries(x.fields).map(([key,f])=>
  `<div class="screen-stat"><span>${esc(f.name[0].toLocaleUpperCase('tr')+f.name.slice(1))}</span><span>${fmt(f.issues)}</span>${f.records?
   btn('screenFilter',fmt(f.records),'filter','q-button tinted','data-key="'+esc(key)+'" title="Sayı ekleri · '+esc(f.name)+' uyarılarını göster"'):'<span>0</span>'}</div>`).join('')
 const note=x.exceptions?' · '+fmt(x.exceptions)+' okunuş istisnası':''
 return `<details class="q-source solution-groups" ${x.issues?'open':''}><summary>${fmt(x.checked)} sayı eki denetlendi · ${fmt(x.issues)} yazım uyarısı${note}</summary>`+
  `<div class="screen-stats"><div class="screen-stat"><span>Alan</span><span>Uyarı</span><span>Kayıt</span></div>${rows}</div>`+
  (x.exception_records?btn('screenFilter','Okunuş istisnaları · '+fmt(x.exception_records)+' kayıt','filter','tinted','data-key="ek_istisna"'):'')+
  help('Alanı filtrelemek için kayıt sayısına tıklayın. Aynı kayıtta birden fazla uyarı olabilir. Önerileri bağlama göre değerlendirin.')+'</details>'
}
function suffixDetails(x){
 if(!x.bulgular?.length&&!x.istisnalar?.length)return ''
 const items=[...(x.bulgular||[]),...(x.istisnalar||[])]
 return '<div class="suffix-list">'+items.map(i=>{
  const detail=i.okunus?
   `<p><b>${esc(i.yazilan)}</b> · Okunuş istisnası</p><p>${esc(i.neden)} Ek “${esc(i.okunus)}” sesine uyuyor.</p>`:
   `<p><b>${esc(i.yazilan)}</b> → <b>${esc(i.oneri.join(' veya '))}</b></p>
    <p>Son sözcük “${esc(i.son_sozcuk)}”. ${esc(i.neden)}</p>`
  return `<div><small>${esc(i.alan)} · ${i.ileti?fmt(i.ileti)+'. ileti · ':''}${fmt(i.konum)}. karakter</small>${detail}</div>`
 }).join('')+'</div>'
}
function textGroups(s){
 const list=Object.entries(s.text_groups||{})
 if(!list.length)return ''
 const rows=list.sort(([,a],[,b])=>b.flagged-a.flagged||b.total-a.total).map(([key,g])=>
   `<div class="screen-stat"><span>${esc(g.name)}<small>${esc(checks[g.tool][0])}</small></span>${btn('screenFilter',fmt(g.total),'filter','q-button tinted',
    'data-key="'+esc(key)+'" title="'+esc(g.name)+' kayıtlarını göster"')}<span>${fmt(g.flagged)}</span></div>`).join('')
 return '<details class="q-source solution-groups text-groups"><summary>Metin bulguları ve benzer kayıtlar</summary>'+
  help('Kayıt sayısına tıklayarak filtreleyin. Bir kayıt birden fazla grupta yer alabilir. Farklı bağlamlı çiftler ve benzer şablonlar tek başına uyarı oluşturmaz.')+
  `<div class="screen-stats"><div class="screen-stat"><span>Grup</span><span>Kayıt</span><span>İşaretli</span></div>${rows}</div></details>`
}
function operationGroups(s){
 const g=s.operation_groups
 if(!g?.groups)return ''
 const rows=Object.entries(g.kinds).sort(([,a],[,b])=>b.groups-a.groups).map(([key,t])=>
  `<div class="screen-stat"><span>${esc(t.name)}<small>${fmt(t.groups)} grup</small></span>${btn('screenFilter',fmt(t.members),'filter','q-button tinted','data-key="'+esc(key)+'" title="Bu türün tüm üyeleri"')}<span>${fmt(t.extra)}</span></div>`).join('')
 return '<details open class="q-source solution-groups"><summary>Aynı işlem ve girdiler · '+fmt(g.groups)+' grup</summary>'+
  help('İlk soru karşılaştırma örneğidir. Diğer sorular incelemeye alınır. Birden fazla anlatım eğitim için yararlı olabilir. Sayılar ve filtreler taranan kapsamı gösterir.')+
  '<div class="line wrap">'+btn('screenFilter','Tüm üyeler · '+fmt(g.members),'filter','tinted','data-key="islem_grubu"')+
  (g.extra?btn('screenFilter','İlk örnek dışındakiler · '+fmt(g.extra),'filter','tinted','data-key="islem_tekrari"'):'')+'</div>'+
  '<div class="screen-stats"><div class="screen-stat"><span>İşlem türü</span><span>Kayıt</span><span>İşaretli</span></div>'+rows+'</div></details>'
}
function paymentAndNameGroups(s){
 const p=s.payments,g=s.name_groups
 const filter=(key,label,n)=>n?btn('screenFilter',label+' · '+fmt(n),'filter','tinted','data-key="'+key+'"'):''
 let html=''
 if(g?.groups){
  html+='<details open class="q-source solution-groups"><summary>Kişi adı değişen '+fmt(g.groups)+' grup</summary>'+
   help('İlk satır karşılaştırma örneğidir. Diğer adlar incelemeye alınır. Gruplar tüm dosyada bulunur. Sayılar ve filtreler taranan kayıtları kapsar.')+
   '<div class="line wrap">'+filter('ad_grubu','Tüm üyeler',g.members)+filter('ad_tekrari','İlk örnek dışındakiler',g.extra)+'</div></details>'
 }
 if(p&&(p.acik||p.esit||p.kalan)){
  html+='<details class="q-source solution-groups"><summary>Ödeme yeterliliği</summary>'+
   help('Ödemeyi bilinen tutarla karşılaştırın. Bu sayılar sorudaki durumu gösterir. Eksik bilgi diğer gruplarla örtüşebilir. Yanıt uyarılarını yukarıdaki İşaretli sütunundan açın.')+
   '<div class="line wrap">'+filter('odeme_acik','Ödeme düşük',p.acik)+filter('odeme_esit','Tam eşit',p.esit)+
   filter('odeme_kalan','Ödeme yüksek',p.kalan)+filter('odeme_eksik_bilgi','Eksik bilgi',p.eksik_bilgi)+'</div></details>'
 }
 return html
}
function overlapSummary(s){
 if(!s.overlap)return ''
 const rows=Object.entries(s.overlap).map(([key,g])=>{
  const n=g.members?btn('screenFilter',fmt(g.members),'filter','q-button tinted','data-key="'+key+'_es" title="Tüm eşleşen kayıtlar"'):'0'
  return `<div class="screen-stat"><span>${esc(checks[key][0])}${g.limited?'<small>Aday sınırına ulaşıldı. Bazı eşleşmeler eksik olabilir.</small>':''}</span>${n}<span>${fmt(g.pairs??g.links)}</span></div>`
 }).join('')
 const full=s.scope==='all'
 return '<details open class="q-source solution-groups"><summary>Ortak metinler ve yanıtlar</summary>'+
  help('Eşleşen kayıt sayısına tıklayıp iki tarafı da inceleyin. Ortak bir kaynak tek başına hata sayılmaz. Çelişkiler elle doğrulanmalıdır.'+
    (full?' Her çift bir kez sayılır.':' Diğer kayıt kapsam dışında olabilir. İki taraf da seçiliyse bağlantı iki kez sayılır.'))+
  '<div class="screen-stats"><div class="screen-stat"><span>Denetim</span><span>Eşleşen</span><span>'+(full?'Çift':'Bağlantı')+'</span></div>'+rows+'</div></details>'
}
function textDetails(k,x,r){
 if(k==='benzer'&&x.eslesmeler?.length){
  const note=x.adet>x.eslesmeler.length?' · En yüksek puanlı '+fmt(x.eslesmeler.length)+' eşleşme gösteriliyor':''
  return '<p>'+esc(x.gerekce)+'</p>'+help(x.oneri)+'<p>'+fmt(x.adet)+' yakın kayıt'+note+'</p>'+
   x.eslesmeler.map(i=>btn('similarRows','#'+fmt(i.eslesen)+' ile karşılaştır · %'+fmt(i.benzerlik),'compare','tinted','data-r="'+r+'" data-ref="'+i.eslesen+'"')).join(' ')
 }
 if(x.eslesmeler?.length){
  const extra=x.adet>x.eslesmeler.length?' · İlk '+fmt(x.eslesmeler.length)+' gösteriliyor':''
  const items=x.eslesmeler.map(i=>{
   const score=i.benzerlik==null?'':' · Yanıt benzerliği %'+fmt(i.benzerlik)
   const count=i.kelime?' · '+fmt(i.kelime)+' ardışık ortak kelime':''
   const pos=i.baslangic?'Başlangıç '+fmt(i.baslangic)+'. ve '+fmt(i.diger_baslangic)+'. kelime':''
   const peer=i.diger?'<p><b>#'+fmt(i.eslesen)+'</b> '+esc(i.diger)+'</p>':''
   const common=i.ortak?'<p><b>Ortak bölüm</b> '+esc(i.ortak)+'</p>':''
   const label=k==='paragraf'?'Ortak bölüm':'#'+fmt(r)
   return `<details class="q-source"><summary>#${fmt(i.eslesen)} · ${esc(i.tur)}${score}${count}</summary>
    <p><b>${label}</b> ${esc(i.kesit)}</p>${peer}${common}<small>${pos}</small>
    ${btn('similarRows','#'+fmt(i.eslesen)+' ile karşılaştır','compare','tinted',`data-r="${r}" data-ref="${i.eslesen}"`)}</details>`
  }).join('')
  const note=k==='celiski'?'Önce iki iddianın öznesini, kapsamını ve doğruluğunu kontrol edin.':k==='paragraf'?'Aynı kaynağı farklı sorularda kullanmak mümkün. Konumlar kaynak içindeki kelime sırasını gösterir.':'Karşılaştırmada yalnızca yanıt metni puanlanır.'
  return '<p>'+fmt(x.adet)+' eşleşme'+extra+'</p>'+help(note)+items
 }

 if(['tekrar','cagri_tekrari','benzer','ad_tekrari','islem_tekrari'].includes(k)&&x.eslesen){
  const score=x.benzerlik==null?'':' · %'+fmt(x.benzerlik)+' metin benzerliği'
  const prefix=k==='islem_tekrari'?'islemgrup_':'adgrup_'
  return `<p>${esc(x.gerekce)}${score}</p><p>${esc(x.oneri)}</p>`+
   btn('similarRows','#'+fmt(x.eslesen)+' ile karşılaştır','compare','tinted',`data-r="${r}" data-ref="${x.eslesen}"`)+
   (x.grup?btn('screenFilter','Grubu göster','filter','tinted','data-key="'+prefix+x.grup+'"'):'')
 }
 const notes=k==='baglam'&&x.istisnalar?.length?
  '<details class="q-source"><summary>Bağlamda karşılığı bulunanlar</summary>'+x.istisnalar.map(i=>
   `<p><b>${esc(i.yazilan)}</b> · ${esc(i.neden)} <small>(${fmt(i.konum)}. karakter)</small></p>`).join('')+'</details>':''
 if(!['temizlik','baglam','dil'].includes(k)||!x.bulgular?.length)return notes?'<p>'+esc(x.gerekce)+'</p>'+notes:''
 return notes+'<div class="suffix-list">'+x.bulgular.map(i=>
   `<div><small>${esc(i.alan)} · ${i.ileti?fmt(i.ileti)+'. ileti · ':''}${fmt(i.konum)}. karakter · Güven düzeyi ${esc(i.guven)}</small>
    <p><b>${esc(i.tur)}</b> · ${esc(i.yazilan)}</p><p>${esc(i.kesit)}</p><p>${esc(i.neden)} Öneri · ${esc(i.oneri)}</p></div>`).join('')+'</div>'
}
async function similarRows(b){
 const ids=[+b.dataset.r,+b.dataset.ref]
 const rows=await Promise.all(ids.map(r=>api('row',{...current(),r})))
 const values=rows.map(row=>row.body.length<60000?j(JSON.parse(row.body)):row.body.slice(0,60000)+'…')
 dialog('Kayıt karşılaştırması','compare',
  `<h3>#${fmt(ids[0])} ve #${fmt(ids[1])}</h3>`+pair(...values),
  btn('screenRow','Gerekçelere dön','left','primary','data-r="'+ids[0]+'"'),true)
}
function dialogGroups(s){
 const d=s.dialogs
 if(!d?.records)return ''
 return '<div class="line wrap">'+btn('screenFilter','Çok turlu hesaplar · '+fmt(d.records)+' kayıt','filter','tinted','data-key="diyalog"')+
   '<span class="muted">'+fmt(d.turns)+' tur · '+fmt(d.followups)+' takip sorusu · '+fmt(d.flagged)+' işaretli kayıt</span></div>'
}
function turnDetails(x){
 if(!x.turlar?.length)return ''
 return '<details class="q-source solution-pair" open><summary>Tur tur sonuç doğrulama</summary>'+
  x.turlar.map(t=>{
   const base=t.dayanak?' · '+fmt(t.dayanak)+'. tura bağlı':''
   const values=t.beklenen!=null?'<p>'+(t.kapsam==='koşul'?'Sınanan koşul':'Beklenen')+'</p><pre>'+esc(t.beklenen)+'</pre>'+
     (t.okunan!=null?'<p>Yanıttan okunan</p><pre>'+esc(t.okunan)+'</pre>':''):''
   return '<div><strong>'+fmt(t.tur)+'. tur'+base+' · '+esc(states[t.durum])+'</strong>'+
     '<p>'+esc(t.gerekce)+'</p>'+values+(t.esitlik?'<small>'+fmt(t.esitlik)+' sayısal eşitlik denetlendi.</small>':'')+'</div>'
  }).join('')+'</details>'
}
function screenSummary(){
 const s=m.eleme
 if(!s)return screening()
 const cards=Object.entries(states).filter(([k])=>k!=='atla'||s.counts[k]).map(([k,name])=>
  `<button class="screen-count ${k}" data-act="screenFilter" data-key="${k}" ${s.counts[k]?'':'disabled'}><span>${esc(name)} ${ic('filter',13)}</span><strong>${fmt(s.counts[k])}</strong></button>`).join('')
 const rows=Object.entries(s.tools).filter(([k,t])=>s.checks.includes(k)||t.ayir).map(([k,t])=>{
  const n=t.incele+t.ayir
  return `<div class="screen-stat"><span>${esc(checks[k][0])}</span><span>${fmt(t.gecti+n)}</span>${n?
   btn('screenFilter',fmt(n),'filter','q-button tinted','data-key="'+k+'" title="Bu aracın işaretlediği kayıtları göster"'):'<span class="muted">—</span>'}</div>`
 }).join('')
 const label={all:'Tüm kayıtlar',filter:'Filtre sonuçları',selected:'Seçili kayıtlar'}[s.scope]
 dialog('Ön eleme raporu · v'+(s.version||'3'),'select',
  `<div class="line wrap"><h3>${label} · ${fmt(s.total)} kayıt</h3><span class="grow"></span><span class="muted">${fmt(s.calls)} araç çağrısı · ${fmt(s.seconds)} sn</span></div>`+
  `<div class="screen-counts">${cards}</div>`+
  help('Bir gruba tıklayarak kayıtları filtreleyin. “Geçti” uygulanan kontrollerde sorun bulunmadığını gösterir. “Öncelikli incele” işaretli kayıtlar dosyada kalır.')+
  (s.review?note('<b>'+fmt(s.review.flagged)+' kayıt · %'+fmt(s.review.percent)+' incelemede</b><br>'+
   fmt(s.review.matches)+' kayıt benzerlik veya tekrar uyarısı aldı (%'+fmt(s.review.match_percent)+'). '+
   fmt(s.review.closable)+' kapatma önerisi var. Oranlar taranan kayıtlar içindeki payı gösterir.'+
   (s.review.flagged?'<div class="line wrap">'+btn('saveReview','İnceleme paketi','export','tinted')+
     help('Uyarılı kayıtlar ve kapsam içindeki karşılaştırmalar · JSONL · İnsan veya MCP için')+'</div>':'')):'')+
  overlapSummary(s)+
  `<div class="screen-stats"><div class="screen-stat"><span>Kontrol</span><span>Sınanan</span><span>İşaretli</span></div>${rows}</div>`+
  (s.formatting?.exception_records?btn('screenFilter','Biçim istisnaları · '+fmt(s.formatting.exception_records)+' kayıt','filter','tinted','data-key="bicim_istisna"'):'')+
  dialogGroups(s)+operationGroups(s)+paymentAndNameGroups(s)+textGroups(s)+repairGroups(s)+suffixGroups(s)+solutionGroups(s)+
  (s.tools.arac.atla?btn('screenFilter','Araç tanımı var, çağrı yok · '+fmt(s.tools.arac.atla),'filter','tinted','data-key="cagrisiz"'):'')+
  (s.calls?help('Çağrının yapısı ve varsa sonuç bağlantısı denetlenir. Araç seçiminin uygunluğu ve sonucun doğruluğu değerlendirilmez.'):'')+
  help('İşaretli sayısı o kontrolde “İncele” veya “Öncelikli incele” önerilen kayıtlardır. Bir kayıt birden fazla kontrolde işaretlenebilir. Rapor, veri düzenlendiğinde temizlenir.'),
  btn('screenSetup','Yeni tarama','settings')+btn('saveScreen','Raporu kaydet','export')+btn('close','Tabloya dön','table','primary'),true)
}
async function screenFilter(b){
 await job('screen_filter',{reportId:m.eleme.id,key:b.dataset.key})
 close();await load(m.id)
}
async function screenRow(b){
 const row=await api('row',{...current(),r:+b.dataset.r,reportId:m.eleme.id})
 const report=row.eleme
 if(!report)throw Error('Bu kayıt son taramanın kapsamı dışında.')
 const details=Object.entries(report.kontroller).map(([k,x])=>{
  const code=x.yontem==='statik_ast'
  const comparison=x.turlar?turnDetails(x):x.cozuldu?`<details class="q-source solution-pair" ${x.durum==='gecti'?'':'open'}><summary>${code?'İşlev ve örnek testler · Statik kontrol':'Hesabı ve yanıtı karşılaştır'}</summary>
    <p>${code?'Sorudan çıkarılan koşullar':'Hesaplanan'}</p><pre>${esc(x.beklenen)}</pre><p>${code?'Kod çalıştırılmadan yapılan karşılaştırma':'Yanıttan okunan'}</p><pre>${esc(x.okunan??(code?x.gerekce:'Ayrıştırılamadı'))}</pre></details>`:''
  const changes=k==='json'&&x.degisiklikler?.length?
   `<details class="q-source" ${x.durum==='gecti'?'':'open'}><summary>Girdiden çıkarılan düzeltmeler</summary><ul>${x.degisiklikler.map(item=>'<li>'+esc(item)+'</li>').join('')}</ul></details>`:''
  return `<div class="q-rating"><div><b>${esc(checks[k][0])}</b>${(k==='sayi_eki'&&suffixDetails(x))||textDetails(k,x,row.r)||'<p>'+esc(x.gerekce)+'</p>'}${comparison}${changes}</div><span class="screen-tag ${x.durum}">${esc(states[x.durum])}</span></div>`
 }).join('')
 const skipped=m.eleme.checks.filter(k=>!Object.hasOwn(report.kontroller,k)).map(k=>checks[k][0])
 dialog('Ön eleme · Kayıt #'+fmt(row.r),'select',
  `<div class="q-report"><div class="q-total"><b>${esc(states[report.durum])}</b>Model kullanılmadı</div>${details}</div>`+
  (['ayir','incele'].includes(report.durum)?'<div class="line wrap">'+
    btn('reviewModel','Yerel modele danış','ai','tinted','data-r="'+row.r+'"')+
    (report.kapatma?btn('previewClose','Kapatmayı önizle','edit','','data-r="'+row.r+'"'):'')+'</div>'+
    help('Danışınca kayıt, bulgular ve varsa kapsam içindeki karşılaştırmalar '+esc(config.url)+' adresine gönderilir. Öneri kaydı değiştirmez.'):'')+
  (skipped.length?help('Uygulanmayan kontroller · '+esc(skipped.join(', '))):'')+
  `<details class="q-source" open><summary>Kaydı göster</summary><pre>${esc(row.body.length<60000?j(JSON.parse(row.body)):row.body.slice(0,60000)+'…')}</pre></details>`,
  btn('screen','Özet rapor','chart')+btn('edit','Kaydı aç','edit','primary','data-r="'+row.r+'"'),true)
}
async function saveReview(){
 const r=await job('review_export',{reportId:m.eleme.id})
 result(note('<b>'+fmt(r.count)+' kayıtlık inceleme paketi hazır.</b><br>'+esc(r.path))+download(r.file))
}
async function reviewModel(b){
 const x=await job('review_model',{reportId:m.eleme.id,r:+b.dataset.r,model:modelInfo()})
 const g=x.gorus, labels={koru:'Koru',duzelt:'Düzelt',cikar:'Çıkar',incele:'İncele'}
 result(note('<b>Yerel model önerisi · '+esc(labels[g.karar])+'</b><p>'+esc(g.gerekce)+'</p>'+
   (g.oneri?'<pre>'+esc(g.oneri)+'</pre>':'')+(x.eksik_baglam?'Tüm eşleşmeler modele iletilemedi. ':'')+
   'Kayıt ve puanlar değişmedi.'))
}
async function previewClose(b){
 const r=+b.dataset.r
 const x=await job('review_close',{reportId:m.eleme.id,r,preview:true})
 dialog('Kapatma önerisi · #'+fmt(r),'edit',help('Solda mevcut kayıt, sağda öneri var. Uygulama yalnızca bu çalışma kaydını değiştirir. Son tarama geçersiz olur.')+
  pair(j(x.before),j(x.after)),btn('screenRow','Geri','left','','data-r="'+r+'"')+
  btn('applyClose','Onayla ve uygula','edit','primary','data-r="'+r+'" data-token="'+esc(x.token)+'"'),true)
}
async function applyClose(b){
 await job('review_close',{reportId:m.eleme.id,r:+b.dataset.r,confirm:true,token:b.dataset.token})
 close();await load(m.id);toast('Tek işaret eklendi. Geri alabilirsiniz.')
}
async function saveScreen(){
 const r=await job('screen_export',{reportId:m.eleme.id})
 result(note(`<b>${fmt(r.count)} kayıtlık JSONL raporu hazır.</b><br>${esc(r.path)}`)+download(r.file))
}


function quality(){
 const best=reportKeys.at(-1)||paths().find(isScore)||'puan'
 const scoreInput=two(field('Puan alanı',best),input('threshold','En düşük puan',85,'','type="number" min="0" max="100"'))
 dialog('Kalite kontrolü','quality',
  `<div class="line">${btn('screen','Ön eleme','select','tinted')}${help('Yerel denetimler · Model gerekmez')}</div>`+
  `<div class="line"><h3>7 ölçüt · 100 puan</h3><span class="grow"></span>${btn('exampleReport','Örnek rapor','chart','tinted')}</div>`+
  limits()+help('Yerel model her ölçüt için puan ve gerekçe verir. Kural uyarıları puanı değiştirmez. Modelin bildirdiği kritik hata ayrı işaretlenir. Örnek raporu model bağlamadan inceleyebilirsiniz.')+
  '<div class="q-section"><h3>Puanla filtrele</h3>'+scoreInput+
  select('criterion','Ölçüt',[['','Toplam puan'],...rubric.map(x=>[x.key,x.label+' · '+x.maximum+' puan'])])+
  two(btn('threshold','Eşiği geçenleri filtrele','filter'),btn('rejected','Modelin işaretledikleri','warn'))+'</div>'+
  '<div class="q-section"><h3>Dosya denetimleri</h3>'+note(`<strong>${fmt(m.issues)} dosya uyarısı</strong> · Bunların ${fmt(m.broken)} tanesi bozuk JSON satırı.<br>${m.context_checked?'Ön eleme raporunda bağlama göre geçerli bulunan kayıtları Biçim istisnaları altında görebilirsiniz.':'Bu eski kopyanın uyarılarını güncellemek için Metin biçimi ile tüm kayıtları tarayın.'}`)+
  two(btn('issues','Sorunları göster','warn'),btn('broken','Bozuk JSON','json'))+
  two(field('Eksik değer aranacak alan',paths().includes('messages[].content')?'messages[].content':m.columns[0]||'','blankField'),`<div style="align-self:end">${btn('blank','Boşları bul','search')}</div>`)+'</div>',
  btn('aiFill','Boşları doldurt','ai','ai')+btn('score','Yapay zekâ ile puanla','ai','primary'),true)
 qualityField()
}
function qualityField(){
 const full=reportKeys.includes(val('field'))
 $('#criterion').closest('label').hidden=!full
 if(!full)$('#criterion').value=''
 $('[data-act="rejected"]').hidden=!full
 updateThreshold()
}
function updateThreshold(){
 const max=rubric.find(x=>x.key===val('criterion'))?.maximum??100
 $('#threshold').max=max
 $('#threshold').value=Math.ceil(.85*max)
}
function qualitySearch(rejected=false){
 const field=val('field').trim(), sub=val('criterion'), rule=[]
 if(!field)throw Error('Önce puan alanını seçin.')
 if(!paths().includes(field)&&!field.includes('['))throw Error('Puan alanı bulunamadı. Önce puanlayın veya mevcut bir alan seçin.')
 if(reportKeys.includes(field)){
  rule.push({op:'eq',field:field+'_detay.elendi',term:String(rejected)})
  if(rejected)return search(rule)
 }
 const value=val('threshold'), maximum=Number($('#threshold').max)
 if(!value||!Number.isFinite(+value)||+value<0||+value>maximum)throw Error('0–'+maximum+' arasında bir eşik girin.')
 rule.push({op:'gte',field:sub?field+'_detay.kriterler.'+sub+'.puan':field,term:value})
 return search(rule)
}
function reportView(rep){
 if(!rep||typeof rep!=='object'||!rep.kriterler||!Array.isArray(rep.kritik_hatalar))throw Error('Bu kayıtta geçerli bir puan raporu yok.')
 const bad=rep.elendi===true
 return `<div class="q-report">
 <div class="q-total ${bad?'q-rejected':''}"><div><b>${bad?'Model kritik hata bildirdi':'Kalite puanı'}</b>
 <small>${bad?'Ölçütlerin toplamı '+esc(rep.ham_toplam)+' puan. Kritik hata nedeniyle nihai puan sıfır.':'7 ölçütün toplamı'}</small></div>
 <strong>${esc(rep.toplam)}<small> / 100</small></strong></div>
 ${rep.kritik_hatalar.map(t=>`<div class="q-alert">${ic('warn',16)}${esc(t)}</div>`).join('')}
 ${(Array.isArray(rep.inceleme_uyarilari)?rep.inceleme_uyarilari:[]).map(t=>note('Puana etkisiz uyarı · '+esc(t))).join('')}
 ${rubric.map(({key,label,maximum})=>{
  const item=rep.kriterler[key]
  if(!item||!Number.isInteger(item.puan)||item.puan<0||item.puan>maximum||typeof item.gerekce!=='string')throw Error('Eksik veya geçersiz ölçüt bilgisi.')
  return `<div class="q-rating"><div><b>${esc(label)}</b><p>${esc(item.gerekce)}</p></div><div class="q-points"><b>${item.puan}</b> / ${maximum}<div class="q-meter"><i style="width:${100*item.puan/maximum}%"></i></div></div></div>`
 }).join('')}</div>`
}
async function showReport(b){
 const row=await api('row',{id:m.id,r:+b.dataset.r})
 const record=JSON.parse(row.body)
 const key=b.dataset.key
 const report=record[key+'_detay']
 const view=reportView(report)
 delete record[key+'_detay']
 dialog('Kalite raporu · Kayıt #'+fmt(row.r),'quality',view+
  '<details class="q-source"><summary>Kaydı incele</summary><pre>'+esc(j(record))+'</pre></details>',
  btn('edit','Kaydı aç','edit','',`data-r="${row.r}"`)+btn('close','Tamam','','primary'),true)
}
function exampleReport(){
 const scores={
  dogruluk:[30,'6 × 6 işleminin sonucu 36 ve alan birimi cm² doğru.'],
  uyum:[14,'İstenen alan veriliyor ancak kullanıcı işlemi de görmek istiyor.'],
  tutarlilik:[15,'Sonuç verilen kenar uzunluğuyla tutarlı. Çelişen bir ifade yok.'],
  turkce:[15,'Kısa yanıt anlaşılır ve birim doğru yazılmış.'],
  ogreticilik:[4,'Alan formülü ve çarpma adımı verilirse çözüm izlenebilir.'],
  bicim:[5,'Sayısal değer ile birim birlikte yazılmış.'],
  ozgunluk:[5,'Yanıtta gereksiz tekrar bulunmuyor.']
 }
 const kriterler=Object.fromEntries(Object.entries(scores).map(([k,[puan,gerekce]])=>[k,{puan,gerekce}]))
 const toplam=Object.values(kriterler).reduce((n,v)=>n+v.puan,0)
 dialog('Örnek kalite raporu','quality',help('Elle hazırlanmış örnek. Model çağrılmadı ve dosyanız değişmedi.')+
  note('<strong>Soru</strong><br>Bir kenarı 6 cm olan karenin alanı kaç cm² olur? İşlemi göster.<br><strong>Yanıt</strong><br>36 cm².')+
  reportView({toplam,kriterler,elendi:false,kritik_hatalar:[]}),
  btn('quality','Kalite kontrolüne dön','left')+btn('score','Yapay zekâ ile puanla','ai','primary'),true)
}
function scoreOptions(){
 return '<div class="line"><h3>7 ölçüt · 100 puan</h3><span class="grow"></span>'+btn('exampleReport','Örnek rapor','chart','tinted')+'</div>'+
  limits()+input('target','Toplam puan alanı',scoreTarget())+'<div class="help" id="scoreFields"></div>'+
  note('Yerel modelin her ölçüt için bir puan ve Türkçe gerekçe vermesi gerekir. Kritik hatada nihai puan 0 olur. Bozuk JSON satırları atlanır. Önizleme tek kayıt içindir. Uygula modeli yeniden çağırır.')
}
function scoreFields(){
 const key=val('target').trim()||'puan'
 $('#scoreFields').textContent='Ayrıntılar '+key+'_detay alanına yazılır. '+(keys(m).includes(key)||keys(m).includes(key+'_detay')?'Aynı adlı puan ve rapor güncellenir. ':'')+'Alan seçmezseniz önceki puanlar hariç tüm kayıt değerlendirilir.'
}
function scoreStats(r){
 return fmt(r.scored)+' kayıt değerlendirildi · '+fmt(r.rejected)+' kritik model uyarısı · '+fmt(r.broken)+' bozuk JSON · '+fmt(r.missing)+' kayıtta alan veya yanıt eksik'
}

const pair=(a,b)=>`<div class="pair"><pre>${esc(a)}</pre><pre>${esc(b)}</pre></div>`
const download=file=>`<a class="button primary" href="/download/${encodeURIComponent(file)}" download="${esc(file)}">${ic('export',16)} Dosyayı indir</a>`
async function compare(){
 const others=files.filter(f=>f.id!==m.id)
 let header=''
 if(sel.size===2){
  const rows=await Promise.all([...sel].map(r=>api('row',{id:m.id,r})))
  const [x,y]=rows.map(a=>JSON.parse(a.body))
  header=`<h3>Seçilen kayıtlar · #${rows[0].r} ve #${rows[1].r}</h3>`
  if([x,y].every(a=>a&&typeof a==='object'&&!Array.isArray(a))){
   header+='<div class="stack">'+[...new Set([...Object.keys(x),...Object.keys(y)])].filter(k=>JSON.stringify(x[k])!==JSON.stringify(y[k])).map(k=>`<h3>${esc(k)}</h3>${pair(j(x[k])??'∅',j(y[k])??'∅')}`).join('')+'</div>'
   if(!header.includes('<pre>'))header+=note('İki kayıt aynı.')
  }else header+=pair(j(x),j(y))
 }
 dialog('Karşılaştır','compare',header+help('İki satırı karşılaştırmak için tabloda iki kayıt seçin. Dosyalar için aşağıdan ikinci çalışma kopyasını belirleyin.')+(others.length?select('other','Karşılaştırılacak dosya',others.map(f=>[f.id,f.name+' · '+fmt(f.count)+' kayıt']))+two(field('Eşleştirme anahtarı','','matchKey','Kayıt sırası'),field('Karşılaştırılacak alan'))+note('İki dosyanın tamamı karşılaştırılır. Anahtar kullanıyorsanız değerler dolu ve benzersiz olmalıdır. Tüm farklar JSONL olarak kaydedilir.'):'') ,btn('import','Dosya aç','open')+(others.length?btn('doCompare','Karşılaştır','compare','primary'):''),true)
}
async function doCompare(){
 const r=await job('compare',{other:val('other'),key:val('matchKey'),field:val('field')})
 const n=r.counts
 result(note(`${fmt(n.same)} aynı · ${fmt(n.changed)} farklı · ${fmt(n.left)} yalnızca ilkinde · ${fmt(n.right)} yalnızca ikincide`)+download(r.file)+help('İlk 30 fark gösteriliyor.')+r.diff.map(d=>`<b>#${d.a??'–'} / #${d.b??'–'}</b>${pair(d.before,d.after)}`).join(''))
}
function exportUI(){
 dialog('Dışa aktar','export',two(scopeUI(),select('format','Çıktı biçimi',formats.slice(0,6).map(k=>[k,k.toUpperCase()])))+input('basename','Dosya adı',m.name.replace(/\.[^.]+$/,'')+'_yeni')+'<div id="tpl" class="stack"></div>'+help('Dosyaya tarih ve benzersiz ek verilir. Kayıt klasörü '+esc(output)),buttons('doExport','Dışa aktar',true,'export'),true)
 modal.dataset.op='export'
 templateUI()
}
function templateUI(){
 const type=val('format')
 const structured=['json','jsonl'].includes(type)
 $('#tpl').innerHTML=['csv','tsv'].includes(type)?note('Tüm ana alanlar sütun olur. Nesne ve diziler JSON metni olarak yazılır.'):`<div class="line"><h3>${structured?'JSON şeması':'Metin şablonu'}</h3><span class="grow"></span>${btn('example','Örnek yerleştir','code')}</div>${area('template','Boş bırakırsanız varsayılan biçim kullanılır.','',6,true)}<div class="flex wrap">${['@n','@row','@data',...paths().slice(0,10)].map(k=>btn('insert','{{'+k+'}}','','',`data-key="${esc(k)}"`)).join('')}</div>${help('Bir alanı {{text}} gibi ekleyin. {{@n}} çıktı sırası, {{@row}} kayıt numarası, {{@data}} kaydın tamamıdır. Eksik yol JSON’da null, metinde boş döner. '+(structured?'Değişkeni çift tırnakla yazın. Tek başına kullanıldığında özgün JSON türünü korur.':''))}`
}
function example(){
 const t=val('format'),k=m.columns.includes('text')?'text':m.columns.includes('soru')?'soru':m.columns[0]||'@data'
 $('#template').value=['json','jsonl'].includes(t)?j({id:'{{@n}}',messages:[{role:'user',content:'{{'+k+'}}'},...(m.columns.includes('yanıt')?[{role:'assistant',content:'{{yanıt}}'}]:[])]}):m.columns.map(k=>(t==='md'?'**'+k+'** · ':'')+'{{'+k+'}}').join(t==='md'?'\n\n':'\n')
}
async function doExport(preview){
 const r=await job('export',{...scope(),format:val('format'),name:val('basename'),template:val('template'),preview})
 if(preview)result(help('İlk 3 kayıt · en fazla 12.000 karakter')+'<pre>'+esc(r.text)+'</pre>')
 else dialog('Dosya hazır','check',note('<strong>'+fmt(r.count)+' kayıt yazıldı.</strong><br>'+esc(r.path))+download(r.file))
}
function settings(){
 dialog('Yerel model ayarları','settings',select('kind','Sunucu türü',[['openai','OpenAI uyumlu · LM Studio, llama.cpp, KoboldCpp'],['ollama','Ollama'],['kobold','KoboldCpp · klasik API']],config.kind)+input('url','Yerel sunucu adresi',config.url)+input('modelName','Model adı',config.name,'Sunucunun varsayılan modeli','list="models"')+'<datalist id="models"></datalist>'+input('apiKey','API anahtarı · isteğe bağlı',sessionKey,'Yalnızca bu sayfa açıkken tutulur','type="password" autocomplete="off"')+help('Yalnızca bu bilgisayardaki HTTP sunucularına bağlanılır. LM Studio için 1234, Ollama için 11434, KoboldCpp için 5001 portu yaygındır. Model sunucusunu ayrıca başlatın.'),btn('models','Bağlantıyı sına','db')+btn('saveModel','Kaydet','check','primary'))
}
const getModel=()=>({url:val('url').trim(),kind:val('kind'),name:val('modelName').trim(),key:val('apiKey')})
async function models(){
 const r=await job('models',{model:getModel()})
 $('#models').innerHTML=opt(r.models)
 if(r.models.length)$('#modelName').value=r.models[0]
 result(note(r.models.length?fmt(r.models.length)+' model bulundu. Listeden bir model seçip kaydedin.':'Sunucuya ulaşıldı, etkin model bulunamadı.'))
}
function ai(task='ask',dest=''){
 dialog('Yapay zekâya sor','ai',`<div class="line">${ic('db',16)}<span class="grow muted ellipsis">${esc(config.name||'Yerel model')} · ${esc(config.url)}</span>${btn('settings','Ayarlar','settings')}</div>`+two(select('task','Görev',[['ask','Veri hakkında soru sor'],['translate','Türkçeye çevir'],['score','Kalite puanı ver'],['fill','Boş alanları doldur'],['custom','Özel talimatla düzenle']],task),scopeUI())+field('Alanlar · birden fazlası için virgülle ayırın',dest,'aiFields','Örn. soru, yanıt veya messages[].content')+'<div id="aiOptions" class="stack"></div>'+area('prompt','Soru veya ek talimat','',4),'<span></span>',true)
 modal.dataset.op='ai'
 aiOptions()
}
function aiOptions(){
 const a=val('task'),ask=a==='ask'
 $('#aiOptions').innerHTML=ask?check('tools','Modele okuma araçlarını kullanma izni ver')+help('Soruya kapsamdan en fazla 12 kısaltılmış örnek eklenir. Araçlar kapsam içinde kayıt okur, metin arar ve alan sayar. Modelin araç çağrılarını desteklemesi gerekir.'): a==='score'?scoreOptions():pathHelp()+note('Önizlemede ilk değişen kayıt gösterilir. Uygulamada model yeniden çalışır. Uzun işlemleri iptal edebilirsiniz. Bozuk JSON satırları atlanır.'+(a==='fill'?' Doldurma için kayıt bağlamı da modele gönderilir.':''))
 if(a==='score')scoreFields()
 $('#result').innerHTML=''
 $('.dfoot').innerHTML=buttons(ask?'ask':'apply',ask?'Sor':'Uygula',!ask,'ai')
}
const aiData=()=>({...scope(),model:modelInfo(),task:val('task'),fields:val('aiFields').split(',').map(s=>s.trim()).filter(Boolean),tools:on('tools'),target:val('target'),prompt:val('prompt')})
async function ask(){
 const r=await job('ask',aiData())
 result(help(fmt(r.examples)+' örnek'+(r.trace.length?' · Araçlar '+esc(r.trace.join(', ')):''))+'<div class="answer">'+esc(r.text)+'</div>')
}
function actionData(){
 const op=modal.dataset.op
 if(op==='ai')return {op,...aiData()}
 return {op,...scope(),field:val('field'),term:val('term'),replacement:val('replacement'),case:on('case'),regex:on('regex'),whole:on('whole'),target:val('target'),after:val('after')==='1',start:val('start'),step:val('step'),pad:val('pad'),prefix:val('prefix'),suffix:val('suffix'),numeric:on('numeric'),typed:on('typed'),value:val('value')}
}
async function mutate(p,preview=false){
 const r=await job('mutate',{...p,preview})
 if(preview&&r.scored!==undefined){
  const ex=r.examples[0]
  result(ex?'<h3>Önizleme · Kayıt #'+fmt(ex.r)+'</h3>'+reportView(ex.report)+
    '<details class="q-source"><summary>Kaydı incele</summary><pre>'+esc(ex.before)+'</pre></details>':
    note('Puanlanabilecek kayıt yok. '+scoreStats(r)))
  return
 }
 if(preview){
  result(note(r.partial?(r.changed?'İlk model değişikliği':'Değişiklik yok'):fmt(r.changed)+' kayıt etkilenecek. En fazla 3 örnek gösterilir.')+r.examples.map(a=>'<h3>Kayıt #'+fmt(a.r)+'</h3>'+pair(a.before,a.after)).join(''))
  return
 }
 close()
 if(r.changed){
  sel.clear()
  const offset=p.op==='add'?Math.floor(Math.max(0,r.meta.count-1)/size)*size:m.filter?0:start
  start=offset;await load(m.id,false)
 }
 if(r.scored!==undefined)return toast(scoreStats(r))
 toast(r.changed?fmt(r.changed)+' kayıt '+(p.op==='undo'?'geri alındı.':'güncellendi.'):'Değişiklik olmadı.')
}
function guide(){
 dialog('Doku kullanım rehberi','info',
  '<h3>1 · Dosyayı açın</h3>'+help('Dosyayı sürükleyin, seçin veya Ctrl + O ile tam yolunu girin. Tam yol, büyük dosyalar için daha az geçici alan kullanır. JSON dizileri kayıt kayıt okunur. Markdown için başlık, paragraf veya satır seçebilirsiniz.')+
  '<h3>2 · Kayıtları keşfedin</h3>'+help('Ctrl + K ile arayın. Filtrele ile koşulları birleştirin. Bir hücreye tıklayarak kaydı, sütun adına tıklayarak alan işlemlerini açın. Alan yönetiminden değer sıklıklarını sayın veya sıralı ad verin.')+
  '<h3>3 · Kapsamı belirleyin</h3>'+help('Tablonun üstündeki kutu görünen sayfayı seçer. İki kayıt seçip Karşılaştır ile farklarını görün. Büyük bir grubu değiştirmek için filtre kullanın. Kapsam menüsünde seçili kayıtlar, filtre veya tüm dosya arasında seçim yapın.')+
  '<h3>4 · Düzenleyin ve kontrol edin</h3>'+help('Önizle ile değişecek kayıtları görün. Uygulanan son veri değişikliği geri alınabilir. Düzenlemeden sonra seçim ve filtre temizlenir. Kalite kontrolünden toplam puanı veya bir ölçütü filtreleyin. Tabloda Puan ve gerekçe ile yedi ölçütün ayrıntılarını açın.')+
  '<h3>5 · Ön eleme yapın</h3>'+help('Ön eleme ekranında kapsamı ve araçları seçin. Taramada model kullanılmaz. Ortak metinler ve yanıtlar bölümünde eşleşen kayıt sayısına tıklayın. Durum düğmesinden metin parçalarını ve karşılaştırmayı açın. Raporu kaydet ile JSONL çıktısını veri düzenlemeden önce saklayın.')+
  '<h3>6 · Yerel modelle çalışın</h3>'+help('Önce model sunucunuzu açın ve Ayarlar üzerinden bağlantıyı sınayın. Yapay zekâya sor ile seçtiğiniz alanları çevirin, puanlayın veya eksikleri tamamlayın. Araçlar yalnızca okur. Büyük işlemlerden önce küçük bir seçim üzerinde deneyin.')+
  '<h3>7 · Dışa aktarın</h3>'+help('Örnek yerleştir ile şemayı başlatın. {{text}} metin alanını, {{messages[0].content}} ilk mesajı, {{@n}} sıra numarasını ekler. Önizlemeyi kontrol edin. Dosya yerel çıktı klasörüne yazılır.')+
  note('Orijinal dosyalar korunur. Düzenlemeler Doku’nun çalışma kopyasında kalır. Yalnızca aktif işlemi iptal edebilirsiniz.'))
}
function confirmDelete(ids){
 dialog('Kayıtları sil','trash',note(fmt(ids.length)+' kayıt çalışma kopyasından silinecek. Son işlem geri alınabilir.'),btn('close','Vazgeç')+btn('deleteConfirmed','Sil','trash','danger'))
 $('#modal').dataset.ids=JSON.stringify(ids)
}
async function column(k){
 const attr='data-path="'+esc(nameFor(k))+'"'
 dialog('Alan · '+k,'columns',`<div class="two">${btn('columnFilter','Filtrele','filter','',attr)}${btn('columnReplace','Bul ve değiştir','replace','',attr)}${btn('freq','Değerleri say','chart','',attr)}${btn('fieldEdit','Alanı düzenle','edit','',attr)}${btn('translate','Türkçeye çevir','ai','ai',attr)}${btn('hide','Alanı gizle','columns','',`data-key="${esc(k)}"`)}</div>`)
}

const actions={
 guide,
 panel:()=>document.body.classList.toggle('collapsed'),
 theme:()=>save('dark',document.documentElement.classList.toggle('dark')),
 table:()=>{mode='grid';render()},
 grid:()=>{mode='grid';render()},
 code:()=>{mode='code';render()},
 import:()=>openFile(),ingest,load:b=>load(b.dataset.id),close,info,
 forget:()=>dialog('Çalışma kopyasını sil','trash',note('Bu kopyadaki tüm düzenlemeler kalıcı olarak silinir. Kaynak dosya korunur. Devam etmek istiyor musunuz?'),btn('close','Vazgeç')+btn('forgetOK','Kopyayı sil','trash','danger')),
 forgetOK:async()=>{await api('forget',{id:m.id});close();await load()},
 view:showView,viewSave:()=>{hidden=keys(m).filter((k,i)=>!on('col'+i));save('hidden'+m.id,hidden);close();return page()},
 togglecols:()=>{const boxes=$$('#modal input[type=checkbox]'),v=boxes.some(b=>!b.checked);boxes.forEach(b=>b.checked=v)},
 hide:b=>{hidden.push(b.dataset.key);save('hidden'+m.id,hidden);close();return page()},
 first:()=>page(0),prev:()=>page(start-size),next:()=>page(start+size),last:()=>page(data.total),
 cancel:async()=>{if(xhr)xhr.abort();if(currentJob)await api('cancel',{job:currentJob})},
 selection:()=>{if(!sel.size)return toast('Satırların solundaki kutularla seçim yapın.');dialog('Seçili kayıtlar','select',note(fmt(sel.size)+' kayıt seçildi. Filtre değiştirildiğinde seçim temizlenir.')+two(btn('ai','Modelle işle','ai'),btn('export','Dışa aktar','export'))+two(btn('compare','Karşılaştır','compare'),btn('delete','Sil','trash','danger')),btn('deselect','Seçimi temizle'))},
 deselect:()=>{sel.clear();close();context()},
 new:()=>edit(null),edit:b=>edit(+b.dataset.r),form:()=>switchEditor('form'),raw:()=>switchEditor('json'),
 copy:async()=>{await navigator.clipboard.writeText(getBody());$('button[data-act="copy"]').textContent='Kopyalandı'},
 saveRow:()=>mutate({op:editId?'edit':'add',scope:'selected',ids:[editId],body:getBody()}),
 removeRow:()=>confirmDelete([editId]),delete:()=>confirmDelete([...sel]),
 deleteConfirmed:()=>mutate({op:'delete',scope:'selected',ids:JSON.parse(modal.dataset.ids)}),
 undo:()=>mutate({op:'undo'}),filter:()=>filter(),clear:()=>search([]),plusRule:()=>addRule(),
 minusRule:b=>{if($$('#rules>.stack').length>1)b.closest('.stack').remove()},
 applyFilter:()=>search(getRules(),val('join')),search:()=>search(val('query')?[{op:'contains',term:val('query')}]:[]),
 column:b=>column(b.dataset.key),columnFilter:b=>filter({field:b.dataset.path}),columnReplace:b=>replace(b.dataset.path),
 replace:()=>replace(),fields,fieldEdit:b=>fieldEdit(b.dataset.path),number:()=>fieldEdit('id','number'),fill:()=>fieldEdit('','fill'),freq:b=>frequency(b.dataset.path),count,
 screen:screenSummary,screenSetup:screening,runScreen,screenFilter,screenRow,similarRows,saveScreen,
 saveReview,reviewModel,previewClose,applyClose,
 quality,issues:()=>search([{op:'issues'}]),broken:()=>search([{op:'broken'}]),
 exampleReport,showReport,threshold:()=>qualitySearch(),rejected:()=>qualitySearch(true),
 blank:()=>search([{op:'blank',field:val('blankField')}]),
 compare,doCompare,export:exportUI,doExport:()=>doExport(false),example,
 insert:b=>{const t=$('#template'),s='{{'+b.dataset.key+'}}';t.setRangeText(s,t.selectionStart,t.selectionEnd,'end');t.focus()},
 settings,models,saveModel:()=>{const {key,...c}=getModel();config=c;sessionKey=key;save('model',c);close();toast('Model ayarları kaydedildi.')},
 ai:()=>ai(),aiFill:()=>ai('fill',val('blankField')),score:()=>ai('score'),translate:b=>ai('translate',b.dataset.path),ask,
 apply:()=>mutate(actionData()),preview:()=>modal.dataset.op==='export'?doExport(true):mutate(actionData(),true)
}
async function invoke(b){
 try{
  const act=b.dataset.act
  if(!m&&!['guide','import','close','ingest','settings','models','saveModel','theme','panel','cancel','load'].includes(act))return openFile()
  if($('#error'))$('#error').textContent=''
  if(act!=='panel'&&innerWidth<=860)document.body.classList.remove('collapsed')
  await actions[act]?.(b)
 }catch(ex){error(ex)}
}
document.addEventListener('click',e=>{
 const b=e.target.closest('[data-act]')
 if(b)return invoke(b)
 if(e.target.closest('input,textarea,select'))return
 const tr=e.target.closest('tr[data-row]')
 if(tr&&!e.target.closest('.sel'))edit(+tr.dataset.row).catch(error)
 else if(innerWidth<=860&&!e.target.closest('aside'))document.body.classList.remove('collapsed')
})
document.addEventListener('change',e=>{
 const t=e.target
 if(t.id==='file')pickFile(t.files[0])
 if(t.id==='format')$('#template')||$('#tpl')?templateUI():detect('a.'+t.value)
 if(t.id==='size'){size=+t.value;save('size',size);page(0).catch(error)}
 if(t.id==='operation')editOptions()
 if(t.classList.contains('ro'))ruleState(t.closest('.stack'))
 if(t.id==='task')aiOptions()
 if(t.id==='criterion')updateThreshold()
 if(t.id==='kind'){$('#url').value='http://127.0.0.1:'+({openai:1234,ollama:11434,kobold:5001}[t.value]);$('#modelName').value=''}
 if(t.id==='selectPage'||t.dataset.r){
  const ids=t.dataset.r?[+t.dataset.r]:data.rows.map(r=>r.r)
  for(const id of ids){if(t.checked)sel.add(id);else sel.delete(id)}
  if(sel.size>10000){sel.clear();toast('10.000 üzerindeki seçimler için filtre kullanın.')}
  context()
 }
})
document.addEventListener('input',e=>{
 if(e.target.id==='target'&&$('#scoreFields'))scoreFields()
 if(e.target.id==='field'&&$('#criterion'))qualityField()
 if(e.target.id==='source')detect(e.target.value)
 if(e.target.id==='findField')fieldList()
 if(e.target.closest('#modal')){$('#error').textContent='';$('#result').innerHTML=''}
})
document.addEventListener('keydown',e=>{
 if(busy.open)return
 if(modal.open){
  if(e.ctrlKey&&e.key==='Enter')$('.dfoot .primary')?.click()
  return
 }
 if(e.ctrlKey&&e.key.toLowerCase()==='k'){e.preventDefault();$('#query').select()}
 if(e.ctrlKey&&e.key.toLowerCase()==='o'){e.preventDefault();openFile()}
 if(e.key==='Enter'){
  if(e.target.id==='query')actions.search().catch(error)
  if(e.target.id==='goto')page(Math.max(0,(Math.floor(+val('goto'))-1)*size)).catch(error)
  if(e.target.classList.contains('metric'))invoke(e.target)
 }
 if(e.key==='Escape')document.body.classList.remove('collapsed')
})
document.addEventListener('dragover',e=>{if(e.dataTransfer.types.includes('Files')){e.preventDefault();if(!modal.open)$('#drag').className='show'}})
document.addEventListener('dragleave',e=>{if(!e.relatedTarget)$('#drag').className=''})
document.addEventListener('drop',e=>{
 e.preventDefault();$('#drag').className=''
 const f=e.dataTransfer.files[0]
 if(f&&!busy.open){if(modal.open&&$('#file'))pickFile(f);else if(!modal.open)openFile(f)}
})
async function init(){
 document.documentElement.classList.toggle('dark',saved('dark',false))
 $$('[data-icon]').forEach(el=>el.insertAdjacentHTML('afterbegin',ic(el.dataset.icon,el.classList.contains('icon')?18:17)))
 const active=await catalog()
 const report=/^#rapor=([0-9a-f]{16})$/.exec(location.hash)
 let id=report?.[1]||saved('current',null)
 if(active){
  try{const r=await job('',{},active);id=r.id||r.meta?.id||id}catch(ex){error(ex)}
 }
 await load(id)
 if(report && m?.id===report[1] && m.eleme)screenSummary()
}
init().catch(error)
})()
