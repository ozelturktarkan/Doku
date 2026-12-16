"""Türkçe düz yazı için yerel denetimler. Öneriler kaynak metne uygulanmaz."""
import re
import unicodedata

CONTEXT = re.compile(r'(?im)^[ \t]*(?:bağlam|context|belgeler|kaynak metin)\s*:\s*')
QUESTION = re.compile(r'(?im)^[ \t]*(?:soru|question)\s*:\s*')
WORDS = re.compile(r"[^\W\d_]+")
TR = str.maketrans('Iİ','ıi')
BLOCK = re.compile(r'```.*?(?:```|\Z)|`[^`\n]+`|<tool_(?:call|response)>.*?(?:</tool_(?:call|response)>|\Z)|'
                   r'https?://[^\s<>]+|[\w.+-]+@[\w.-]+\.\w+',re.S|re.I)
OTHER = re.compile(r'^(?:\{|\[\s*(?:[{\d"\]-]|true\b|false\b|null\b|\[\s*[\[\d{"\]-])|<\?xml|<records>|<tool_call>|---\s*\n|-\s+\w+:\s)')
CONVERT = re.compile(r'(?i)\b(?:çevir(?:i|in)?|tercüme|translate|ingilizce (?:yaz|cevap|yanıt)|in english|'
                     r'almanca yaz|fransızca yaz|diline çevir|sadece kod|only code)\b')


def lower(text):
    return unicodedata.normalize('NFC',text).translate(TR).lower()


def context(d,q):
    """Bağlam, asıl soru ve özgün metindeki başlangıç konumları."""
    q=q if isinstance(q,str) else ''
    for field in ('bağlam','baglam','context'):
        val=d.get(field)
        if isinstance(val,str):
            return val,q,None,0
    m=CONTEXT.search(q)
    if m:
        mark=next(QUESTION.finditer(q,m.end()),None)
        if mark:
            return q[m.end():mark.start()],q[mark.end():],m.end(),mark.end()
    return None,q,None,0


def parts(d,q,a):
    msgs=d.get('messages')
    if isinstance(msgs,list):
        turns=((i,m.get('role'),m.get('content')) for i,m in enumerate(msgs,1) if isinstance(m,dict))
    else:
        turns=((None,'user',q),(None,'assistant',a))
    for index,role,t in turns:
        if role not in ('user','assistant') or not isinstance(t,str) or not t.strip():
            continue
        if role=='user':
            ctx,question,start,stop=context({},t)
            if ctx is not None:
                yield 'bağlam',index,ctx,start
                yield 'soru',index,question,stop
                continue
        yield 'soru' if role=='user' else 'yanıt',index,t,0
    ctx,_,offset,_=context(d,q)
    if ctx and offset is None:
        yield 'bağlam',None,ctx,0
    if not isinstance(msgs,list) and not q and not a:
        for key in ('metin','text','content','$'):
            if isinstance(d.get(key),str):
                yield 'metin',None,d[key],0
                break


def finding(area,index,text,offset,start,end,kind,why,tip,confidence='yüksek'):
    return dict(tur=kind,alan=area,ileti=index,konum=start+offset+1,
                yazilan=text[start:end][:160],kesit=text[max(0,start-45):end+45][:240].strip(),
                neden=why,oneri=tip,guven=confidence)


def verdict(found,ok,**info):
    if found:
        first=found[0]
        return 'incele',f"{first['alan'].capitalize()} · {first['neden']}",dict(bulgular=found,**info)
    return ('gecti',ok,info) if info else ('gecti',ok)


def mask(t):
    # Konumları koru. JSON, kod ve araç adları Türkçe cümle değildir.
    return BLOCK.sub(lambda m:' '*len(m[0]),t)


UNIT=re.compile(r'(?<!\w)\d+(?:[.,]\d+)?\s*(?P<u>saat|yıl|gün|ay|hafta|dakika|saniye|km|metre|kg|litre|TL|lira|dolar|kişi)(?:ler|lar)?\s+(?P=u)\b',re.I)
STUCK=re.compile(r'\b[a-zçğıöşü]{4,}([A-ZÇĞİÖŞÜ][a-zçğıöşü]{2,})\b')
REPEAT=re.compile(r"\b([A-Za-zÇĞİÖŞÜçğıöşü]{3,})[ \t]+\1\b",re.I)
DOUBLE=set('sık yavaş zaman ayrı adım tek tekrar azar pırıl pır ara satır yer tane göz nokta halka yemek bol küçük uzun güzel bütün büyük çeşit hızlı bir tam açık renk karşı parça kat yan güzel doğru derin diye türlü kendi çabuk sıra ağır yavaş tatlı afiyet kolay hemen aşağı bison yol ufak peş ciddi yüz kaç baş kör çok yüksek katman damla hayır evet hoş'.split())
DOUBLE.update('harf köy gün aşama ince üçer tabaka tarih kare taze canlı teker sakin tigris küp tak nokta iç içe çeşit derece kana yudum hece grup sınıf sene sıra wiki saat yıl'.split())
SAFE_NAMES={'dearMoon','WordPress','StackOverflow','camelCase','pascalCase','javaScript'}
SUSPECT=re.compile(r'(?i)\b(?:abon[e] ol(?:un|mayı)?|sepete ekle|hemen satın al|kampanyayı kaçırma|'
                   r'buraya tıklayın|tüm çerezleri kabul et|reklamı geç|devamını oku|sponsorlu içerik|'
                   r'en uygun fiyatlı.{1,45}biletini bulun)(?:\b|(?=(?-i:[A-ZÇĞİÖŞÜ])))')
ARTIFACTS=[
    (re.compile(r'\b\d+(?:[.,]\d+)?\s*(?:kms?\s+km|kgs?\s+kg)\b',re.I),'Birim tekrarı','Ölçü birimi art arda yazılmış.','Tek birim bırakıp sayıyla arasına boşluk koyun.'),
    (re.compile(r'\[\[(?=[^\W\d_])|(?:\[\d{1,3}\]){2,}|&(?:nbsp|amp|quot|lt|gt);|</?(?:br|p|div|span|a|strong|li|img)\b[^>\n]{0,160}>',re.I),
     'İşaretleme kalıntısı','Ham bağlantı, etiket veya kaynak işareti olabilir.','Görünen metni koruyup gereksiz işaretleri kaldırın.'),
    (re.compile(r'\[email\s*protected\]|\[(?:reklam|kaynak belirtilmeli|citation needed)\]',re.I),
     'Yer tutucu','Kaynakta metin yerine bir yer tutucu var.','Gizlenmiş bilgiyi tahmin etmeden cümleyi kontrol edin.'),
    (SUSPECT,'Site metni','Tanıtım veya sayfa komutu olabilir.','Yanıtın amacıyla ilgisizse çıkarın.'),
]
CUT=re.compile(r'(?:[,;:]|\b(?:dolayısıyla|çünkü|ancak|veya|örneğin|fakat|ile|ve|yani))\s*$',re.I)
DEFINITION=re.compile(r'^\s+(?:türüdür|çeşididir|sınıfıdır|örneğidir)\b',re.I)
ORIGINAL_NAME=re.compile(r'(?i)\((?:arapça|rusça|çince|japonca|korece|farsça)\s*:\s*[^();\n]{1,90}(?=[;)])')


def cleanup(text,area,index,t,offset,found,technical):
    def add(m,kind,why,tip,certainty='yüksek'):
        if len(found)<12:
            found.append(finding(area,index,t,offset,m.start(),m.end(),kind,why,tip,certainty))
    for m in UNIT.finditer(text):
        add(m,'Birim tekrarı','Sayıdan sonra aynı birim iki kez yazılmış.',m[0].rsplit(None,1)[0])
    for m in REPEAT.finditer(text):
        if DEFINITION.match(text[m.end():m.end()+20]):
            # “Programlanabilir termostat termostat türüdür” sözünde ikinci ad sınıfı belirtir.
            continue
        if lower(m[1]) in {'milyon','milyar','trilyon'} and re.search(r'\bbir\s+$',text[max(0,m.start()-10):m.start()],re.I):
            continue
        if lower(m[1]) in DOUBLE or (m[1][0].isupper() and m[0].split()[1][0].isupper()) or text[m.end():m.end()+1]=='-' or text[max(0,m.start()-6):m.start()].rstrip()[-1:].isdigit():
            continue
        if m[0].split()[1][0].isupper() and re.match(r'\s+[A-ZÇĞİÖŞÜ]\b',text[m.end():]):
            continue
        add(m,'Sözcük tekrarı','Aynı sözcük arka arkaya geçiyor.','İkileme veya özel ad değilse tekini bırakın.','orta')
    for m in STUCK.finditer(text):
        if technical or m[0] in SAFE_NAMES:
            continue
        add(m,'Bitişik sözcük','Sözcük içinde yeni cümle başlamış olabilir.',
            text[m.start():m.start(1)]+' '+m[1]+' · özel ad olup olmadığını kontrol edin.','orta')
    if not technical:
        for m in re.finditer(r'\bve[A-ZÇĞİÖŞÜ](?= [A-ZÇĞİÖŞÜ][a-zçğıöşü])',text):
            add(m,'Bitişik sözcük','Bağlaç ile başlık arasında boşluk eksik olabilir.','ve '+m[0][-1],'orta')
    for pattern,kind,why,tip in ARTIFACTS:
        if kind in ('İşaretleme kalıntısı','Site metni') and technical:
            continue
        for m in pattern.finditer(text):
            if kind=='Birim tekrarı' and re.fullmatch(r'.*\b(km|kg)\s+\1',m[0],re.I):
                continue
            add(m,kind,why,tip,'orta' if kind in ('İşaretleme kalıntısı','Site metni') else 'yüksek')
    if area in ('yanıt','metin') and len(text)>48 and text[-1:]!=' ':
        m=CUT.search(text)
        if m:
            add(m,'Yarım cümle','Metin bağlaç veya devam bekleyen işaretle bitiyor.','Son cümleyi kaynağıyla karşılaştırın.','orta')


BROKEN=re.compile(r'\ufffd+|[\x00-\x08\x0b\x0c\x0e-\x1f]|(?:Ã[\xa7¶¼‡–œ]|Ä[±Ÿ°ž]|Å[Ÿž]|â€[™œ“”¦]|Â )')
EN=set('the that this there these those in of on an is are and or was were with by from for to it you your can how what why where when which please answer tell does do did as be if then should has have who will write complete paragraph following not let me about important event text translate'.split())
TR_WORDS=set('bir ve bu ile da de için ne nasıl neden olarak olan hangi nedir en çok daha tarafından gibi var ise ancak mi mı birini olduğunu veya olarak gelen arasında yanıt cevabı sadece göre için cevap sonra her ilk değil ya böyle ben o aşağıdaki önce ilgili içinde yapılır edilebilir tüm metin türkçe hakkında kaç verilmiştir'.split())
LANGSETS={
    'İngilizce':EN,
    'Almanca':set('der die das ist sind zu von und auf in mit für aus nicht des dem den ein eine sie wie was dieser wird ich erklär bitte'.split()),
    'Fransızca':set('le la les des du est sont qui que par dans une un de sur cette pour avec et ce nous vous quelle comment'.split()),
    'İspanyolca':set('el la las los del para con es en esta por unos cómo una de que se como este su son un'.split())}
FOREIGN=re.compile(r'[\u0400-\u052f\u0600-\u06ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]')
QUOTE=re.compile(r'“[^”\n]+”|"[^"\n]+"|«[^»\n]+»')


def language(text,area,index,t,offset,found,translated):
    for m in BROKEN.finditer(text):
        found.append(finding(area,index,t,offset,m.start(),m.end(),'Bozuk karakter',
                    'Karakter kaybı veya yanlış kodlama izi var.','Özgün metnin kodlamasını kontrol edin.'))
        if len(found)>=8:
            return
    if translated or area=='bağlam':
        return
    # Bir yabancı eser adı veya ödünç sözcük tek başına dil uyarısı üretmez.
    plain=ORIGINAL_NAME.sub(lambda m:' '*len(m[0]),text)
    plain=QUOTE.sub(lambda m:' '*len(m[0]),plain)
    for m in re.finditer(r'[^.!?:\n]+',plain):
        line=m[0].strip()
        if len(line)<18:
            continue
        if len(re.findall(r'\([^()]{0,45}\b(?:19|20)\d\d\)',line))>=2:
            continue  # Birden çok tarihli eser künyesi
        words=WORDS.findall(lower(line))
        if len(words)<4 or line.replace("'","").istitle() or re.search(r'\w+\(.*\)|\b(?:def |return |for \w+ in )',line):
            continue
        tr=sum(w in TR_WORDS for w in words)
        name=None
        for lang,lexicon in LANGSETS.items():
            hits=[w for w in words if w in lexicon]
            if len(set(hits))>=3 and len(hits)>=max(3,len(words)*.28) and len(hits)>tr+1:
                name=lang
                break
        if area=='soru' and lower(line).startswith(('write a continuation for this paragraph','complete the following phrase')):
            name='İngilizce'
        if not name and len(FOREIGN.findall(line))>=max(15,len(line)*.7):
            name='Farklı yazı sistemi'
        if name:
            pos=m.start()+len(m[0])-len(m[0].lstrip())
            found.append(finding(area,index,t,offset,pos,min(m.end(),pos+140),
                         'Dil geçişi',name+' ağırlıklı bir cümle saptandı.',
                         'Alıntı, özgün başlık veya istenen dil değilse Türkçeleştirin.','orta'))
            break


def check(d,q,a,enabled):
    tools={}
    if str(d.get('language') or d.get('dil') or 'tr').lower() not in ('tr','turkish','türkçe','tr-tr','tur'):
        return tools
    clean=[]; lang=[]; seen=False
    translated=bool(isinstance(q,str) and CONVERT.search(q[:450]))
    structured=d.get('category')=='structured_output' or d.get('domain')=='synthetic-json'
    tech=structured or d.get('category')=='tool_calling' or d.get('domain')=='synthetic-code' or (
        isinstance(q,str) and re.search(r'\b(?:html|xml|markdown|python|javascript|json|camelcase|etiket\w*|kod bloğu)\b',q[:450],re.I))
    for area,index,t,off in parts(d,q,a):
        if not t.strip() or (structured and area=='yanıt') or OTHER.match(t.lstrip()):
            continue
        # Soru içine gömülü JSON girdisi kasıtlı olarak bozuk olabilir.
        if area=='soru' and (structured or re.search(r'\bjson\b',t[:350],re.I)):
            t=t.split('\n\n',1)[0]
        masked=mask(t)
        if not masked.strip():
            continue
        seen=True
        if 'temizlik' in enabled and len(clean)<12:
            cleanup(masked,area,index,t,off,clean,tech)
        if 'dil' in enabled and len(lang)<8:
            language(masked,area,index,t,off,lang,translated)
    if seen:
        if 'temizlik' in enabled:
            tools['temizlik']=verdict(clean,'Taranan yazıda belirgin metin kalıntısı veya tekrar bulunmadı.')
        if 'dil' in enabled:
            tools['dil']=verdict(lang,'Belirgin kodlama veya beklenmeyen dil geçişi bulunmadı.')
    return tools
