"""Ana Optimizasyon Koordinatörü - algoritma.py'den wrapper"""
from backend.algoritma import optimize_kesim as _optimize_kesim_original

def optimize_kesim(parcalar, stok_boyu, fire_payi=3):
    """
    Ana optimizasyon fonksiyonu - backward compatible wrapper.

    Args:
        parcalar: [(uzunluk, adet, poz), ...] liste
        stok_boyu: Stok boyu mm
        fire_payi: Testere payı mm

    Returns:
        [{"cubuk_no", "kesimler", "kullanilan", "fire", "stok_boyu", "verimlilik"}, ...]
    """
    return _optimize_kesim_original(parcalar, stok_boyu, fire_payi)
