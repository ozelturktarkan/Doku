"""Soru çözücülerinin paylaştığı, yanıttan bağımsız sonuç biçimi."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Result:
    name: str
    expected: str
    method: str
    mode: str = 'final'
    steps: tuple = ()
    # Yalnızca bu soru türünde işlemi ve istenen çıktıyı belirleyen girdiler.
    # Boşsa işlem tekrarı hakkında karar verme.
    inputs: tuple = ()


def require(condition):
    if not condition:
        raise ValueError('Kalıp, sınır veya tek çözüm koşulu sağlanmadı.')


def numbers(text):
    parts = text.split(', ')
    require(len(parts) <= 64 and all(len(x)<=10 for x in parts))
    return list(map(int,parts))
