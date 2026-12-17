"""Veri içindeki araç tanımını, çağrıyı ve sonuç bağlantısını çevrimdışı denetler."""
import math

from veri import blank, parse


def decode(value, label):
    if not isinstance(value, str):
        return value
    try:
        return parse(value)
    except (ValueError, RecursionError) as e:
        raise ValueError(f'{label} geçerli JSON içermiyor. {e}') from e


def tagged(text, tag):
    start, end = '<'+tag+'>', '</'+tag+'>'
    prefix, *parts = text.split(start)
    if end in prefix:
        raise ValueError(f'{start} açılış etiketi eksik.')
    for part in parts:
        body, closing, rest = part.partition(end)
        if not closing or end in rest:
            raise ValueError(f'{start} etiketleri eşleşmiyor.')
        yield body.strip()


def function(value, label):
    fn = value.get('function', value) if isinstance(value, dict) else None
    if not isinstance(fn, dict) or not isinstance(fn.get('name'), str) or not fn['name'].strip():
        raise ValueError(f'{label} için geçerli bir araç adı yok.')
    return fn


class SchemaLimit(Exception):
    pass


def validate(value, spec, path, warnings, depth=0, root=None, budget=None):
    """JSON Schema'nın yaygın alt kümesi. Belirsiz kısıtları incelemeye bırakır."""
    if budget is None:
        root, budget = spec, [10000]
    budget[0] -= 1
    if depth > 24 or budget[0] < 0:
        raise SchemaLimit
    if not isinstance(spec, dict):
        warnings.append(f'{path} şeması çözümlenemedi.')
        return
    known = {'type','description','title','default','examples','nullable','properties','required',
             'additionalProperties','items','prefixItems','enum','minimum','maximum','minItems','maxItems',
             'minLength','maxLength','const','$defs','$ref','anyOf','oneOf'}
    other = spec.keys()-known
    if other:
        warnings.append(f'{path} için {min(other)} kısıtı sınanamadı.')
    if value is None and spec.get('nullable') is True:
        return
    if '$ref' in spec:
        ref = spec['$ref']
        defs = root.get('$defs')
        if (not isinstance(ref,str) or not ref.startswith('#/$defs/') or
                not isinstance(defs,dict) or ref[8:] not in defs):
            warnings.append(f'{path} için yerel şema başvurusu çözülemedi.')
        else:
            validate(value,defs[ref[8:]],path,warnings,depth+1,root,budget)
    for mode in ('anyOf','oneOf'):
        if mode not in spec:
            continue
        options = spec[mode]
        if not isinstance(options,list) or not options:
            warnings.append(f'{path} için {mode} tanımı geçersiz.')
            continue
        hits, uncertain = 0, False
        for option in options:
            notes = []
            try:
                validate(value,option,path,notes,depth+1,root,budget)
            except ValueError:
                continue
            if notes:
                uncertain = True
            else:
                hits += 1
                if mode=='anyOf':
                    break
        if uncertain and (mode=='oneOf' or not hits):
            warnings.append(f'{path} için {mode} seçenekleri tam sınanamadı.')
        elif hits != 1:
            raise ValueError(f'{path} değeri {mode} koşuluna uymuyor.')
    types = {'string':isinstance(value, str), 'integer':type(value) is int,
             'number':type(value) in (int, float), 'boolean':type(value) is bool,
             'array':isinstance(value, list), 'object':isinstance(value, dict), 'null':value is None}
    kind = spec.get('type')
    allowed = kind if isinstance(kind, list) else [kind]
    if kind is not None:
        if not allowed or any(not isinstance(k, str) or k not in types for k in allowed):
            warnings.append(f'{path} için tanınmayan veri türü.')
        elif not any(types[k] for k in allowed):
            raise ValueError(f'{path} için beklenen tür {" / ".join(allowed)}, gelen {next(k for k in types if types[k])}.')
    choices = [spec['const']] if 'const' in spec else spec.get('enum')
    if choices is not None:
        if not isinstance(choices, list):
            warnings.append(f'{path} için geçersiz enum tanımı.')
        elif not any(x == value and isinstance(x, bool) == isinstance(value, bool) for x in choices):
            raise ValueError(f'{path} izin verilen değerler arasında değil.')
    if isinstance(value, dict):
        required, props = spec.get('required', []), spec.get('properties', {})
        if not isinstance(props, dict) or not isinstance(required, list) or not all(isinstance(k,str) for k in required):
            raise ValueError(f'{path} için properties veya required hatalı.')
        for key in required:
            if key not in value:
                raise ValueError(f'{path}.{key} zorunlu alanı eksik.')
        for key, item in value.items():
            extra = spec.get('additionalProperties')
            if key in props:
                validate(item, props[key], f'{path}.{key}', warnings, depth+1,root,budget)
            elif extra is False:
                raise ValueError(f'{path}.{key} ek alanına izin verilmiyor.')
            elif isinstance(extra, dict):
                validate(item, extra, f'{path}.{key}', warnings, depth+1,root,budget)
            elif extra is None and 'properties' in spec:
                warnings.append(f'{path}.{key} parametresi tanımda yok.')
    elif isinstance(value, list):
        prefix = spec.get('prefixItems', [])
        if not isinstance(prefix, list):
            raise ValueError(f'{path} için prefixItems bir liste olmalı.')
        for i, item in enumerate(value):
            rule = prefix[i] if i < len(prefix) else spec.get('items', {})
            if rule is False:
                raise ValueError(f'{path}[{i}] fazladan bir öğe.')
            if rule is not True:
                validate(item, rule, f'{path}[{i}]', warnings, depth+1,root,budget)
    if types['number']:
        if type(value) is float and not math.isfinite(value):
            raise ValueError(f'{path} sonlu bir sayı olmalı.')
        size, lo, hi = value, 'minimum', 'maximum'
    elif types['array'] or types['string']:
        size = len(value)
        lo, hi = ('minItems','maxItems') if types['array'] else ('minLength','maxLength')
    else:
        return
    for key in (lo, hi):
        if key in spec:
            limit = spec[key]
            if type(limit) not in (int, float):
                warnings.append(f'{path} için {key} sayısal değil.')
            elif (size < limit if key == lo else size > limit):
                raise ValueError(f'{path} için {key} sınırı {limit}, verilen {size}.')


def check(d, collected=None):
    """Son asistan çağrısı eğitim hedefi olabilir. Ardından sonuç şart değil."""
    messages = d.get('messages', [])
    if not isinstance(messages, list):
        messages = []
    messages = [m for m in messages if isinstance(m, dict)]
    if d.get('tool_calls') is not None or d.get('function_call') is not None:
        messages.append({**d, 'role':'assistant'})
    elif not messages:
        for key in ('answer','cevap','yanıt','yanit','output','response','completion'):
            if isinstance(d.get(key), str):
                messages.append(dict(role='assistant', content=d[key]))
                break
    definitions, warnings, names, pending, seen = {}, [], [], {}, set()
    sources = [d[key] for key in ('tools','functions') if d.get(key) is not None]
    answers = count = 0

    def add_tools(source):
        tools = decode(source, 'Araç listesi')
        if not isinstance(tools, list):
            raise ValueError('Araç tanımları liste olmalı.')
        for tool in tools:
            fn = function(tool, 'Araç tanımı')
            name = fn['name']
            if name in definitions:
                warnings.append(f'{name} birden fazla kez tanımlı.')
            definitions[name] = fn.get('parameters', fn.get('input_schema'))

    def add_call(call):
        nonlocal count
        count += 1
        fn = function(call, f'{count}. çağrı')
        name = fn['name']
        args = decode(fn.get('arguments'), f'{name} argümanları')
        if not isinstance(args, dict):
            raise ValueError(f'{name} için arguments bir nesne olmalı.')
        if call.get('type','function') != 'function':
            warnings.append(f'{name} için çağrı türü tanınmadı.')
        if name not in definitions and sources:
            raise ValueError(f'{name} tanımlı araçlar arasında yok.')
        if definitions.get(name) is None:
            warnings.append(f'{name} için parametre şeması yok. Yalnızca çağrı yapısı kontrol edildi.')
        else:
            validate(args, definitions[name], name, warnings)
        key = call.get('id')
        if key is not None:
            if not isinstance(key, str) or not key.strip() or key in seen:
                raise ValueError(f'{name} çağrı kimliği geçersiz veya tekrarlanmış.')
            seen.add(key)
        else:
            key = count
        pending[key] = name
        names.append(name)
        if collected is not None:
            collected.append((name,args))

    def result(msg):
        nonlocal answers
        key, name = msg.get('tool_call_id'), msg.get('name')
        if key is None:
            candidates = [k for k,v in pending.items() if not name or v == name]
            if not candidates:
                raise ValueError('Araç sonucunun eşleşen çağrısı yok.')
            key = candidates[0]
            if isinstance(key, str) or len(candidates) > 1 and name:
                warnings.append('Sonuçta çağrı kimliği yok. Eşleşmeyi kontrol edin.')
        if not isinstance(key, (int, str)) or key not in pending or (name and pending[key] != name):
            raise ValueError('Araç sonuç kimliği veya adı önceki çağrıyla eşleşmiyor.')
        if blank(msg.get('content')):
            warnings.append(f'{pending[key]} için araç sonucu boş.')
        pending.pop(key)
        answers += 1

    try:
        for msg in messages:
            if msg.get('role') in ('system','developer') and isinstance(msg.get('content'),str):
                sources.extend(tagged(msg['content'], 'tools'))
        for source in sources:
            add_tools(source)
        for msg in messages:
            role, content = msg.get('role'), msg.get('content')
            text = content if isinstance(content, str) else ''
            if role in ('function','tool'):
                result(msg)
                continue
            if role == 'user' and text.lstrip().startswith('<tool_response>'):
                for response in tagged(text, 'tool_response'):
                    result(dict(content=response))
                continue
            if role not in ('user','assistant'):
                continue
            if pending:
                warnings.append('Sonuç gelmeden sonraki konuşma turu başlamış.')
                pending.clear()
            if role == 'assistant':
                calls = msg.get('tool_calls')
                if calls is not None:
                    if not isinstance(calls, list):
                        raise ValueError('tool_calls bir liste olmalı.')
                    for call in calls:
                        add_call(call)
                if msg.get('function_call') is not None:
                    add_call(msg['function_call'])
                # Örnek kod bloklarındaki etiketler gerçek araç çağrısı değildir.
                if 'tool_call' in text:
                    plain = '\n'.join(text.split('```')[::2])
                    for payload in tagged(plain, 'tool_call'):
                        add_call(decode(payload, 'Araç çağrısı'))
    except SchemaLimit:
        return 'incele', 'Şema derinlik veya işlem sınırını aştı.', count
    except (ValueError, RecursionError) as e:
        return 'ayir', str(e)[:400], count
    if pending and answers and len(pending) < count and messages[-1].get('role') in ('tool','function','user'):
        warnings.append('Bazı araç sonuçları eksik.')
    if warnings:
        return 'incele', ' '.join(warnings[:3])[:400], count
    if count:
        listed = ', '.join(dict.fromkeys(names))[:140]
        return 'gecti', f'{count} çağrının adı ve argümanları şemayla uyumlu. {answers} sonuç eşleşti. Araçlar · {listed}', count
    if sources:
        return 'atla', 'Araç tanımı var, çağrı yok. Çağrısız yanıt tek başına hata sayılmaz.', 0
    return None
