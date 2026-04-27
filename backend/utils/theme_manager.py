"""
backend/utils/theme_manager.py — Tema Yöneticisi
=================================================
ThemeManager; dark/light tema geçişini yönetir.
Qt içermez — saf Python, birim test edilebilir.

Tema bilgisi app_config.json'da "tema" anahtarı altında saklanır.
Windows'ta sistem teması winreg üzerinden okunabilir.

Kullanım:
    from backend.utils.theme_manager import ThemeManager
    tm = ThemeManager()

    colors = tm.get_colors()          # aktif tema renk dict'i
    tm.set_theme("light")             # temayı değiştir + config'e yaz
    theme = tm.detect_system_theme()  # Windows kayıt defterinden oku
"""

import os
import json

from backend.config import APP_CONFIG_FILE, RENKLER, LIGHT_RENKLER
from backend.log import log


class ThemeManager:
    """
    Dark / light tema yöneticisi. Qt gerektirmez.

    Desteklenen temalar: "dark", "light"
    Varsayılan: "dark"
    """

    DESTEKLENEN_TEMALAR = ("dark", "light")

    def __init__(self) -> None:
        self._config_path = APP_CONFIG_FILE
        self._aktif_tema: str = self._yukle_config()

    # ─────────────────────────────────────────────
    #  Public API
    # ─────────────────────────────────────────────

    def get_active_theme(self) -> str:
        """Aktif tema adını döner: 'dark' veya 'light'."""
        return self._aktif_tema

    def set_theme(self, name: str) -> None:
        """
        Temayı değiştir ve app_config.json'a yaz.

        Args:
            name: 'dark' veya 'light'

        Raises:
            ValueError: Desteklenmeyen tema adı verilirse
        """
        if name not in self.DESTEKLENEN_TEMALAR:
            raise ValueError(
                f"Desteklenmeyen tema: '{name}'. "
                f"Geçerli değerler: {self.DESTEKLENEN_TEMALAR}"
            )
        self._aktif_tema = name
        self._kaydet_config(name)
        log.info(f"[ThemeManager] Tema değişti: {name}")

    def get_colors(self) -> dict:
        """
        Aktif temaya ait renk sözlüğünü döner.

        Returns:
            RENKLER (dark) veya LIGHT_RENKLER (light)
        """
        return RENKLER if self._aktif_tema == "dark" else LIGHT_RENKLER

    def detect_system_theme(self) -> str:
        """
        Windows kayıt defterinden sistem temasını okur.

        Returns:
            'dark' veya 'light' (okuma başarısızsa 'dark' döner)
        """
        try:
            import winreg
            key_path = (
                r"Software\Microsoft\Windows\CurrentVersion"
                r"\Themes\Personalize"
            )
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
                val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
                detected = "light" if val == 1 else "dark"
                log.debug(f"[ThemeManager] Sistem teması tespit edildi: {detected}")
                return detected
        except Exception as exc:
            log.debug(f"[ThemeManager] Sistem teması okunamadı: {exc}")
            return "dark"

    # ─────────────────────────────────────────────
    #  Dahili yardımcılar
    # ─────────────────────────────────────────────

    def _yukle_config(self) -> str:
        """app_config.json'dan tema ayarını yükler. Yoksa 'dark' döner."""
        try:
            if os.path.exists(self._config_path):
                with open(self._config_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                tema = data.get("tema", "dark")
                if tema in self.DESTEKLENEN_TEMALAR:
                    return tema
                log.warning(
                    f"[ThemeManager] Geçersiz tema değeri '{tema}', 'dark' kullanılıyor."
                )
        except Exception as exc:
            log.warning(f"[ThemeManager] Config okunamadı: {exc}")
        return "dark"

    def _kaydet_config(self, tema: str) -> None:
        """app_config.json'a tema ayarını yazar (mevcut anahtarlar korunur)."""
        try:
            data: dict = {}
            if os.path.exists(self._config_path):
                with open(self._config_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
            data["tema"] = tema
            with open(self._config_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as exc:
            log.error(f"[ThemeManager] Config yazılamadı: {exc}")
