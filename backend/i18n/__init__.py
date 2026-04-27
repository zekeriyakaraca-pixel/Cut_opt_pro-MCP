"""
backend/i18n/__init__.py
========================
Basit JSON tabanlı i18n (uluslararasılaştırma) modülü.

Kullanım:
    from backend.i18n import tr
    label = tr("stok_yonetimi")  # → "Stok Yönetimi" (TR) veya "Stock Management" (EN)
"""

import json
import os
from typing import Optional

_LANG_DIR = os.path.dirname(os.path.abspath(__file__))
_dil: str = "tr"
_sozluk: dict = {}
_fallback: dict = {}


def _yukleme(dil: str) -> dict:
    """Verilen dile ait JSON sözlüğü yükler."""
    dosya = os.path.join(_LANG_DIR, f"{dil}.json")
    try:
        with open(dosya, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}
    except json.JSONDecodeError:
        return {}


def init(dil: Optional[str] = None) -> None:
    """
    i18n sistemini başlatır. dil parametresi verilmezse
    app_config.json'dan okur, yoksa "tr" varsayılanı kullanılır.
    """
    global _dil, _sozluk, _fallback

    if dil is None:
        # app_config.json'dan oku
        try:
            from backend.veri import load_app_config
            cfg = load_app_config()
            dil = cfg.get("dil", "tr")
        except Exception:
            dil = "tr"

    _dil = dil
    _sozluk = _yukleme(dil)
    _fallback = _yukleme("tr")  # her zaman Türkçe yedek


def tr(key: str, **kwargs) -> str:
    """
    Verilen anahtarın aktif dildeki karşılığını döndürür.
    Anahtar bulunamazsa Türkçe'ye (fallback) düşer.
    Türkçe'de de yoksa anahtarı döndürür (kayıp çeviri görünür olsun).

    Opsiyonel format parametreleri desteklenir:
        tr("n_kayit_silindi", n=5)  →  "5 kayıt silindi"
    """
    global _sozluk, _fallback

    # Sözlük henüz yüklenmemişse başlat
    if not _sozluk and not _fallback:
        init()

    metin = _sozluk.get(key) or _fallback.get(key) or key
    if kwargs:
        try:
            metin = metin.format(**kwargs)
        except (KeyError, ValueError):
            pass
    return metin


def aktif_dil() -> str:
    """Şu an aktif olan dil kodunu döndürür: 'tr' veya 'en'."""
    return _dil


# Modül ilk import edildiğinde otomatik başlat
init()
