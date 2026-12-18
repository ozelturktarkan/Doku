"""En uzun sözcük örnekleri. Kullanıcı kodu çalıştırılmaz."""
import ast
import re
from .ortak import require


def shape(node):
    return ast.dump(node,include_attributes=False)


def verify(text,with_class):
    before,block,after=text.strip().split(chr(96)*3)
    require(block.startswith('python\n') and not re.search(r'\d|\b(?:sonuncu|sonuncuyu)\b',before+after))
    src=block[7:].strip()
    require(len(src)<=2000 and src.count('(')<48 and src.count('[')<32 and src.count('.')<48)
    # Gömülü uzun ifadeler ve alışılmadık karakterler ayrıştırıcıya gitmez.
    require(re.fullmatch(r"""[\w \n\t"'(),.=:#\[\]]+""",src))
    tree=ast.parse(src)
    prefix="""def en_uzun_kelime(kelimeler):
    return max(kelimeler, key=len, default=None)
"""
    if with_class:
        prefix+="""
class KelimeListesi:
    def __init__(self):
        self.kelimeler = []
    def ekle(self, kelime):
        self.kelimeler.append(kelime)
    def en_uzun(self):
        return en_uzun_kelime(self.kelimeler)

liste = KelimeListesi()
"""
    wanted=ast.parse(prefix).body
    require([shape(n) for n in tree.body[:len(wanted)]]==[shape(n) for n in wanted])
    statements=tree.body[len(wanted):]
    words=[]
    outs=[]
    lines=src.splitlines()
    def word(n):
        require(isinstance(n,ast.Constant) and isinstance(n.value,str) and n.value.isalpha())
        return n.value
    for stmt in statements:
        require(isinstance(stmt,ast.Expr) and isinstance(stmt.value,ast.Call))
        call=stmt.value
        require(len(call.args)==1 and not call.keywords)
        target=ast.unparse(call.func)
        if with_class and target=='liste.ekle':
            words.append(word(call.args[0]))
            continue
        require(target=='print')
        if with_class:
            require(ast.unparse(call.args[0])=='liste.en_uzun()')
        else:
            arg=call.args[0]
            require(isinstance(arg,ast.Call) and ast.unparse(arg.func)=='en_uzun_kelime')
            require(len(arg.args)==1 and not arg.keywords and isinstance(arg.args[0],ast.List))
            words=[word(n) for n in arg.args[0].elts]
        expected=str(max(words,key=len,default=None))
        comment=lines[stmt.end_lineno-1].partition('#')[2].strip()
        require(comment==expected)
        outs.append(expected)
    require(outs and words and (not with_class or (outs[0]=='None' and outs[-1]==max(words,key=len))))
    return 'AST ve beklenen örnek çıktılar · '+', '.join(outs)
