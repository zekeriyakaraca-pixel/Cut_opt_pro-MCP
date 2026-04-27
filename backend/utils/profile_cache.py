"""
backend/utils/profile_cache.py — Profil Veritabanı Singleton Cache
====================================================================
Uygulama genelinde tek bir profil DB örneği tutar.
config.py'deki statik dict'lerin üzerine ek bir katman olarak çalışır:
  - Singleton pattern  → her yerden aynı nesneye erişilir
  - invalidate()       → DB dosyası değiştiğinde cache'i temizleyip yeniden yükler
  - Qt bağımlılığı yok → birim test edilebilir

Kullanım:
    from backend.utils.profile_cache import ProfileCache

    cache = ProfileCache.get()        # singleton
    cache.load()                      # varsayılan DB yolu (config.PROFIL_DB_FILE)
    profil = cache.find("IPE200")     # {'kod': 'IPE200', 'kg_m': 20.1, ...}
    ipe_profiller = cache.by_tip("IPE")
    cache.invalidate()                # temizle (sonraki find() yeniden yükler)
"""

from __future__ import annotations

import os
import json
import threading
from typing import Optional
from backend.log import log


class ProfileCache:
    """Singleton — profil veritabanı için merkezi, yeniden yüklenebilir cache."""

    _instance: Optional["ProfileCache"] = None
    _lock = threading.Lock()

    # ─────────────────────────────────────────────
    #  Singleton Oluşturma
    # ─────────────────────────────────────────────
    def __new__(cls) -> "ProfileCache":
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
        return cls._instance

    @classmethod
    def get(cls) -> "ProfileCache":
        """Singleton örneğini döner."""
        return cls()

    # ─────────────────────────────────────────────
    #  İç Veri Yapıları
    # ─────────────────────────────────────────────
    def _init_storage(self) -> None:
        """Boş veri yapılarını hazırlar (her load/invalidate çağrısında sıfırlanır)."""
        self._db_path: str = ""
        self._items: list[dict] = []               # Tüm profil kayıtları
        self._by_kod: dict[str, dict] = {}         # {kod: profil_dict}
        self._by_kod_norm: dict[str, dict] = {}    # {normalize(kod): profil_dict}
        self._by_tip: dict[str, list[dict]] = {}   # {tip: [profil_dict, ...]}
        self._kg_m: dict[str, float] = {}          # {kod: kg_m}
        self._loaded: bool = False

    # ─────────────────────────────────────────────
    #  Yükleme
    # ─────────────────────────────────────────────
    def load(self, db_path: str = None) -> None:
        """
        Profil veritabanını diskten yükler ve index'leri oluşturur.

        Args:
            db_path: JSON dosyasının yolu. None verilirse config.PROFIL_DB_FILE kullanılır.
        """
        if db_path is None:
            from backend.config import PROFIL_DB_FILE
            db_path = PROFIL_DB_FILE

        self._init_storage()
        self._db_path = db_path

        if not os.path.exists(db_path):
            log.warning(f"ProfileCache: '{db_path}' bulunamadı — config fallback kullanılıyor.")
            self._load_from_config()
            return

        try:
            with open(db_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            profiller = data.get("profiller", [])
            self._build_indexes(profiller)
            log.info(f"ProfileCache: {len(self._items)} profil yüklendi → '{db_path}'")
        except Exception as e:
            log.error(f"ProfileCache: Yükleme hatası — {e}. Config fallback.")
            self._load_from_config()

    def _load_from_config(self) -> None:
        """config.PROFIL_DB statik listesini (fallback) kullanır."""
        from backend.config import PROFIL_DB
        self._build_indexes(PROFIL_DB)
        log.info(f"ProfileCache: config fallback — {len(self._items)} profil.")

    def _build_indexes(self, profiller: list[dict]) -> None:
        """Ham liste → O(1) arama dict'leri."""
        from backend.config import normalize_kod

        self._items = profiller
        for p in profiller:
            kod = p.get("kod", "")
            if not kod:
                continue
            tip = p.get("tip", "Diğer")
            kg = p.get("kg_m", 0.0)

            self._by_kod[kod] = p
            self._by_kod_norm[normalize_kod(kod)] = p
            self._by_tip.setdefault(tip, []).append(p)
            self._kg_m[kod] = kg

        self._loaded = True

    # ─────────────────────────────────────────────
    #  Sorgu API'si
    # ─────────────────────────────────────────────
    def _ensure_loaded(self) -> None:
        """Henüz yüklenmemişse otomatik yükle."""
        if not self._loaded:
            self.load()

    def find(self, kod: str) -> Optional[dict]:
        """
        Profil koduna göre profil dict'ini döner.

        Arama sırası:
          1. Tam eşleşme
          2. Normalize eşleşme (büyük/küçük harf, x/X/* ayraç bağımsız)
          3. Bulunamazsa None

        Returns:
            {'kod': ..., 'tanim': ..., 'kg_m': ..., 'tip': ...} veya None
        """
        self._ensure_loaded()
        if not kod:
            return None
        if kod in self._by_kod:
            return self._by_kod[kod]
        from backend.config import normalize_kod
        return self._by_kod_norm.get(normalize_kod(kod))

    def by_tip(self, tip: str) -> list[dict]:
        """
        Belirli profile tipine ait profil listesini döner.

        Args:
            tip: 'IPE', 'HEA', 'CHS', 'RHS', 'Köşebent', vb.

        Returns:
            Profil dict listesi. Bulunamazsa boş liste.
        """
        self._ensure_loaded()
        return self._by_tip.get(tip, [])

    def all_codes(self) -> list[str]:
        """Veritabanındaki tüm profil kodlarını döner (combobox için)."""
        self._ensure_loaded()
        return list(self._by_kod.keys())

    def all_items(self) -> list[dict]:
        """Tüm profil kayıtlarını (dict listesi) döner."""
        self._ensure_loaded()
        return list(self._items)

    def all_tips(self) -> list[str]:
        """Mevcut tüm profil tiplerini döner."""
        self._ensure_loaded()
        return list(self._by_tip.keys())

    def get_kg_m(self, kod: str) -> float:
        """
        Profil koduna göre kg/m ağırlık değerini döner.

        Returns:
            kg/m değeri. Bulunamazsa 0.0.
        """
        self._ensure_loaded()
        if not kod:
            return 0.0
        if kod in self._kg_m:
            return self._kg_m[kod]
        profil = self.find(kod)
        return profil.get("kg_m", 0.0) if profil else 0.0

    def get_tip(self, kod: str) -> str:
        """Profil koduna göre tip döner. Bulunamazsa 'Diğer'."""
        self._ensure_loaded()
        profil = self.find(kod)
        return profil.get("tip", "Diğer") if profil else "Diğer"

    def get_tanim(self, kod: str) -> str:
        """Profil koduna göre tanım döner. Bulunamazsa kodu kendisi döner."""
        self._ensure_loaded()
        profil = self.find(kod)
        return profil.get("tanim", kod) if profil else kod

    # ─────────────────────────────────────────────
    #  Cache Yönetimi
    # ─────────────────────────────────────────────
    def invalidate(self) -> None:
        """
        Cache temizler. Sonraki sorguda otomatik yeniden yüklenir.
        Profil DB dosyası güncellendiğinde çağrılır.
        """
        prev_path = getattr(self, "_db_path", "")
        self._init_storage()
        # Yolu sakla — invalidate() + find() = yeniden yükleme
        self._db_path = prev_path
        log.info("ProfileCache: Cache temizlendi (invalidate).")

    def reload(self) -> None:
        """Cache temizler ve hemen yeniden yükler."""
        path = getattr(self, "_db_path", None)
        self.invalidate()
        self.load(path if path else None)

    def is_loaded(self) -> bool:
        """Verinin yüklenmiş olup olmadığını döner."""
        return getattr(self, "_loaded", False)

    def stats(self) -> dict:
        """
        Cache durum istatistiklerini döner (debug/monitoring için).

        Returns:
            {
                'loaded': bool,
                'total_profil': int,
                'tip_sayisi': int,
                'db_path': str
            }
        """
        self._ensure_loaded()
        return {
            "loaded":       self._loaded,
            "total_profil": len(self._items),
            "tip_sayisi":   len(self._by_tip),
            "db_path":      self._db_path,
        }
