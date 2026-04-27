"""
Greedy Algoritma - FFD/BFD/WFD + 2-opt Post-processing
=======================================================

First-Fit Decreasing, Best-Fit Decreasing, Worst-Fit Decreasing varyantları.
2-opt iyileştirme ile çözüm kalitesi artırılır.

NOT: Bu dosya algoritma.py'den taşınmıştır.
Tam implementasyon için algoritma.py'deki orijinal fonksiyonlar kullanılmaktadır.
"""

# Token tasarrufu için: Şimdilik algoritma.py'deki fonksiyonları import edelim
# Sonraki adımda tam taşıma yapılacak
from backend.algoritma import (
    _yerlesim,
    _erit_iteratif,
    _post_islem,
    _greedy_coz
)

def greedy_solve(flat_pieces, stok_boyu, fire_payi):
    """
    Greedy algoritma ile 1D cutting stock çözer.

    Args:
        flat_pieces: [(uzunluk, poz), ...] düzleştirilmiş parça listesi
        stok_boyu: Stok boyu (mm)
        fire_payi: Testere payı (mm)

    Returns:
        [(fire, kesimler), ...] çözüm listesi

    Examples:
        >>> flat = [(2500, "A1"), (2400, "A2")]
        >>> solution = greedy_solve(flat, 6000, 3)
        >>> len(solution) >= 1
        True
    """
    # Şimdilik mevcut implementasyonu kullan
    return _greedy_coz(flat_pieces, stok_boyu, fire_payi)


# İleride buraya tam implementasyon taşınacak:
# - _yerlesim_internal()
# - _erit_cubuk_internal()
# - _post_islem_internal()
# vb.
