"""
Ortak Yardımcı Fonksiyonlar - Algoritma Modülü
===============================================

Tüm optimizasyon algoritmalarının kullandığı paylaşılan fonksiyonlar.
"""

from typing import List, Tuple

# Tip tanımları
CuttingPattern = Tuple[int, List[Tuple[int, str]]]  # (fire, [(uzunluk, poz), ...])
FlatPieces = List[Tuple[int, str]]  # [(uzunluk, poz), ...]


def score_solution(cubuklar: List[CuttingPattern]) -> Tuple[int, int]:
    """
    Çözümün skorunu hesaplar (küçük = daha iyi).

    Args:
        cubuklar: [(fire, kesimler), ...] listesi

    Returns:
        (cubuk_sayisi, toplam_fire)

    Examples:
        >>> cubuklar = [(100, [(2500, "A1")]), (200, [(2400, "A2")])]
        >>> score_solution(cubuklar)
        (2, 300)
    """
    cubuk_sayisi = len(cubuklar)
    toplam_fire = sum(fire for fire, _ in cubuklar)
    return (cubuk_sayisi, toplam_fire)


def format_result(cubuklar: List[CuttingPattern], stok_boyu: int) -> List[dict]:
    """
    Çözümü standart formata çevirir.

    Args:
        cubuklar: [(fire, kesimler), ...] listesi
        stok_boyu: Kullanılan stok boyu (mm)

    Returns:
        [{
            "cubuk_no": int,
            "kesimler": [(uzunluk, poz), ...],
            "kullanilan": int (mm),
            "fire": int (mm),
            "stok_boyu": int (mm),
            "verimlilik": float (%)
        }, ...]

    Examples:
        >>> cubuklar = [(100, [(2500, "A1"), (2400, "A2")])]
        >>> result = format_result(cubuklar, 6000)
        >>> result[0]["cubuk_no"]
        1
        >>> result[0]["fire"]
        100
    """
    return [
        {
            "cubuk_no": i + 1,
            "kesimler": kesimler,
            "kullanilan": stok_boyu - fire,
            "fire": fire,
            "stok_boyu": stok_boyu,
            "verimlilik": round((stok_boyu - fire) / stok_boyu * 100, 1)
        }
        for i, (fire, kesimler) in enumerate(cubuklar)
    ]


def flatten_pieces(parcalar: List[Tuple[int, int, str]]) -> FlatPieces:
    """
    Parça listesini düzleştirir: (uzunluk, adet, poz) → [(uzunluk, poz), ...]

    Args:
        parcalar: [(uzunluk, adet, poz), ...] listesi

    Returns:
        [(uzunluk, poz), ...] listesi (adet kadar tekrar)

    Examples:
        >>> parcalar = [(2500, 3, "A1"), (2400, 2, "A2")]
        >>> flat = flatten_pieces(parcalar)
        >>> len(flat)
        5
        >>> flat[0]
        (2500, 'A1')
    """
    flat = []
    for uzunluk, adet, poz in parcalar:
        for _ in range(adet):
            flat.append((uzunluk, poz))
    return flat
