"""Türkçe alışveriş problemlerinde bilinen en düşük maliyeti kuruşla denetle."""
import re
from metin import lower


PRICE = r'\d{1,8}(?:[.,]\d{1,2})?'
NAME = r'[A-ZÇĞİÖŞÜ][a-zçğıöşüâîû]{1,39}'
ORDER = re.compile(
    rf"(?P<name>{NAME}),? tanesi (?P<price>{PRICE}) TL olan (?P<count>[1-9]\d{{0,7}}) (?P<item>\w+)"
    rf"(?:(?P<unknown> ve birkaç kalem)| ve tanesi (?P<price2>{PRICE}) TL olan (?P<count2>[1-9]\d{{0,7}}) \w+)?"
    rf" alıyor\. (?P=name) (?P<form>ödemeyi )?(?P<paid>{PRICE}) TL ile (?(form)yapıyor|ödeme yapıyor)\. "
    rf"(?P=name) ne kadar para üstü alır\?"
)
SUBTOTAL = re.compile(r"defterlerin tutarı (\d{1,8})\s*[×x*]\s*(\d{1,8}(?:[.,]\d{1,2})?)\s*=\s*(\d{1,16}(?:[.,]\d{1,2})?) tl")
SHORT = re.compile(r"(?<![\d,.-])(\d{1,16}(?:[.,]\d{1,2})?) tl (?:eksik|açık|kısa|daha gerek)")
CHANGE = re.compile(r"(?<![\d,.])(-?\d{1,16}(?:[.,]\d{1,2})?) tl para üstü (?:alır|kalır|verilir|alacak)\b")
FINAL = re.compile(r"(-?\d{1,16}(?:[.,]\d{1,2})?)(?: TL)?\.?")


def cents(value):
    whole, _, part = value.lstrip('-').replace(',', '.').partition('.')
    return (-1 if value.startswith('-') else 1) * (100 * int(whole) + int(part.ljust(2, '0')))


def tl(value):
    lira, kurus = divmod(value, 100)
    return str(lira) if kurus == 0 else f'{lira},{kurus:02d}'


def purchase(q):
    if not isinstance(q, str) or len(q) > 1024:
        return None
    m = ORDER.fullmatch(' '.join(q.split()))
    if not m or (m['unknown'] and m['item'] != 'defter'):
        return None
    return m


def check(m, answer):
    if not m:
        return None
    qty, unit, paid = int(m['count']), cents(m['price']), cents(m['paid'])
    cost = qty * unit
    if m['price2']:
        cost += int(m['count2']) * cents(m['price2'])
    balance = paid - cost
    partial = bool(m['unknown'])
    kind = 'acik' if balance < 0 else 'esit' if balance == 0 else 'kalan'
    info = dict(bilinen_kurus=cost, odeme_kurus=paid, fark_kurus=balance,
                eksik_bilgi=partial, sinif=kind)
    reason = f'Bilinen tutar {tl(cost)} TL, ödeme {tl(paid)} TL. '
    if balance < 0:
        reason += f'{tl(-balance)} TL eksik. '
    elif balance == 0:
        reason += 'Ödeme bilinen tutara tam eşit. '
    elif partial:
        reason += f'Kalemlerden önce {tl(balance)} TL kalır. '
    else:
        reason += f'Para üstü {tl(balance)} TL. '

    def result(state, detail):
        return state, (reason + detail).strip(), info

    text = str(answer).strip()
    if len(text) > 4096:
        return result('incele', 'Uzun yanıt otomatik doğrulanamadı.')
    t = lower(' '.join(text.split()))
    if partial:
        for count, price, subtotal in SUBTOTAL.findall(t):
            factors = (int(count), cents(price))
            if not (factors == (qty, unit) or (int(count)*100 == unit and cents(price) == qty*100)) or cents(subtotal) != cost:
                return result('ayir', f'Defter hesabı {qty} × {tl(unit)} = {tl(cost)} TL olmalı.')
    given = FINAL.fullmatch(text.rsplit('**Cevap:**', 1)[-1].strip())
    claims = [cents(s) for s in CHANGE.findall(t)]
    if given:
        claims.append(cents(given[1]))
    no_change = re.search(r'para üstü (?:alamaz|alınamaz|yok|kalmaz|verilemez|çıkmaz|olmaz)', t)
    if not partial and balance >= 0:
        if no_change:
            claims.append(0)
        if not claims:
            return result('incele', 'Yanıttaki para üstü okunamadı.')
        if any(x != balance for x in claims):
            return result('ayir', 'Verilen para üstü hesapla uyuşmuyor.')
        return result('gecti', 'Para üstü doğrulandı.')
    if any(x != 0 for x in claims):
        return result('ayir' if balance <= 0 else 'incele', 'Bu bilgilerle söz konusu para üstü verilemez.')
    if partial and balance > 0:
        if not claims and not no_change and 'kalem' in t and re.search(r'fiyat|ücret|tutar', t) and re.search(
                r'cevaplanamaz|hesaplanamaz|belirlenemez|bilinemez|bulunamaz|belirsiz|belli değil', t):
            return result('gecti', 'Kalemlerin toplam maliyeti bilinmediğinden para üstü belirlenemiyor.')
        return result('incele', 'Kalem sayısı ve fiyatı eksik. Para üstü bilinmiyor.')
    if any(cents(s) != -balance for s in SHORT.findall(t)):
        return result('ayir', 'Belirtilen açık bilinen tutarla uyuşmuyor.')
    insufficient = re.search(r'yetmez|yetmiyor|karşılamaz|karşılamıyor|yetersiz|eksik kal|eksiktir|aş[ıa]yor|aşar|daha gerek', t)
    if balance == 0:
        insufficient = re.search(r'tamamını|tamamı |eşit|para kalm|para kalmaz|sadece defter|yalnızca defter|ancak defter|tam karşı',t)
    unknown = not partial or ('kalem' in t and re.search(
        r'bilinm|bilinem|belirlenem|hesaplanam|belirtilmem|belli değil|bilmek gerek|bilinmesi gerek|bağlı',t))
    if no_change and insufficient and unknown:
        return result('gecti', 'Ödeme sınırı ve para üstü alınamayacağı açıklanmış.')
    return result('incele', 'Para üstü alınamaz. '+(
        'Kalemlere ne kadar daha ödeneceği bilinmiyor.' if partial else 'Eksik ödeme açıklanmalı.'))
