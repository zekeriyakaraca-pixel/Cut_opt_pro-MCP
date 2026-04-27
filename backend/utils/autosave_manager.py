"""
backend/utils/autosave_manager.py — Otomatik Kaydetme & Recovery
================================================================
AutosaveManager; beklenmedik kapanmalara karşı kurtarma dosyası yönetir.
Qt içermez — saf Python, birim test edilebilir.

Recovery dosyası: {proje_dir}/.kesim_recovery.json
Format:
    {
        "timestamp": "2026-03-19T14:30:00",
        "proje_dir": "...",
        "data": { ... }         # tam proje verisi
    }

Kullanım (main.py):
    from backend.utils.autosave_manager import AutosaveManager
    mgr = AutosaveManager(self.proje_dir)

    # QTimer (her 5 dk):
    if state.is_dirty:
        path = mgr.save_recovery(self.data)

    # Başlangıçta:
    if mgr.has_recovery():
        data = mgr.load_recovery()

    # Başarılı kayıt sonrası:
    mgr.clear_recovery()
"""

import json
import os
from datetime import datetime
from typing import Optional

from backend.log import log


class AutosaveManager:
    """
    Otomatik kaydetme & kurtarma dosyası yöneticisi.
    Qt gerektirmez — saf Python.
    """

    RECOVERY_FILENAME = ".kesim_recovery.json"

    def __init__(self, proje_dir: str, interval_sec: int = 300) -> None:
        """
        Args:
            proje_dir:    Recovery dosyasının kaydedileceği dizin.
                          Proje değiştiğinde update_proje_dir() ile güncelle.
            interval_sec: Autosave aralığı (saniye) — QTimer için referans.
        """
        self._proje_dir   = proje_dir
        self.interval_sec = interval_sec

    # ─────────────────────────────────────────────
    #  Public API
    # ─────────────────────────────────────────────

    def save_recovery(self, data: dict) -> str:
        """
        Proje verisini recovery dosyasına yazar.

        Args:
            data: Tam proje veri sözlüğü (self.data)

        Returns:
            Yazılan dosya yolu

        Raises:
            OSError: Dosya yazılamazsa
        """
        path = self._recovery_path()
        payload = {
            "timestamp": datetime.now().isoformat(),
            "proje_dir": self._proje_dir,
            "data":      data,
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        log.debug(f"[AutosaveManager] Recovery kaydedildi: {path}")
        return path

    def load_recovery(self) -> Optional[dict]:
        """
        Recovery dosyasını yükler.

        Returns:
            Proje veri sözlüğü (data), yoksa None
        """
        path = self._recovery_path()
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                payload = json.load(f)
            data = payload.get("data")
            log.info(f"[AutosaveManager] Recovery yüklendi: {payload.get('timestamp', '?')}")
            return data
        except Exception as exc:
            log.error(f"[AutosaveManager] Recovery okunamadı: {exc}")
            return None

    def clear_recovery(self) -> None:
        """Recovery dosyasını siler (başarılı kayıt sonrası çağrılır)."""
        path = self._recovery_path()
        if os.path.exists(path):
            os.remove(path)
            log.debug(f"[AutosaveManager] Recovery silindi: {path}")

    def has_recovery(self) -> bool:
        """Recovery dosyası mevcut mu?"""
        return os.path.exists(self._recovery_path())

    def recovery_timestamp(self) -> Optional[str]:
        """
        Recovery dosyasının kayıt zamanını döner (insan okunabilir).

        Returns:
            "GG.AA.YYYY SS:DD" formatı, yoksa None
        """
        path = self._recovery_path()
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                payload = json.load(f)
            ts = payload.get("timestamp", "")
            if ts:
                dt = datetime.fromisoformat(ts)
                return dt.strftime("%d.%m.%Y %H:%M")
        except Exception:
            pass
        return None

    def update_proje_dir(self, proje_dir: str) -> None:
        """
        Proje değiştiğinde recovery dizinini güncelle.
        Eski dizindeki recovery dosyası silinmez (farklı proje için geçerli olabilir).
        """
        self._proje_dir = proje_dir

    # ─────────────────────────────────────────────
    #  Dahili yardımcılar
    # ─────────────────────────────────────────────

    def _recovery_path(self) -> str:
        """Recovery dosyasının tam yolunu döner."""
        if not self._proje_dir:
            # Proje dizini yoksa BASE_DIR kullan
            from backend.config import BASE_DIR
            return os.path.join(BASE_DIR, self.RECOVERY_FILENAME)
        return os.path.join(self._proje_dir, self.RECOVERY_FILENAME)
