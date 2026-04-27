"""
backend/reports/base.py — Temel Rapor Sınıfı ve Ortak Sabitler
================================================================
Tüm rapor modülleri bu modülden ortak sabitleri ve
BaseReport sınıfını miras alır.
"""

from abc import ABC, abstractmethod


# ─────────────────────────────────────────────
#  ORTAK RENK PALETİ
# ─────────────────────────────────────────────

class PDFColors:
    """PDF raporlarında kullanılan renk sabitleri."""
    HEADER_BG       = "#131c2e"   # Koyu lacivert (başlık arka planı)
    LOGO_BLUE       = "#56c8f5"   # Logo mavisi
    TAGLINE_ORANGE  = "#f97316"   # Alt yazı turuncusu
    ACCENT_BLUE     = "#1e90d4"   # Vurgu mavisi
    FIRE_RED        = "#e05252"   # Fire/kayıp kırmızısı
    DARK_GRAY       = "#444444"   # Metin gri
    MEDIUM_GRAY     = "#666666"   # Açıklama metni
    LINE_BLUE       = "#1e90d4"   # Çizgi rengi

    # Pozisyon renk paleti (kesim blokları)
    POSITION_PALETTE = [
        "#2d7dd2", "#43a87a", "#e0852a", "#9b59b6", "#e05252",
        "#1abc9c", "#f39c12", "#2980b9", "#8e44ad", "#27ae60"
    ]


class ExcelColors:
    """Excel raporlarında kullanılan renk sabitleri."""
    HEADER_DARK     = "151a1e"    # Koyu başlık
    ACCENT_BLUE     = "2d7dd2"    # Ana mavi
    ACCENT_BLUE_LT  = "dbeeff"    # Açık mavi arka plan
    GREEN_LIGHT     = "e0f5ec"    # Yeşil arka plan
    RED_ACCENT      = "e05252"    # Kırmızı vurgu
    RED_LIGHT       = "fdeaea"    # Açık kırmızı arka plan
    DARK_GRAY       = "2e3740"    # Koyu gri metin
    LIGHT_GRAY      = "f0f4f8"    # Açık gri arka plan
    WHITE           = "FFFFFF"    # Beyaz
    BORDER_GRAY     = "CCCCCC"    # Kenarlık grisi


# ─────────────────────────────────────────────
#  BASE REPORT SINIFI
# ─────────────────────────────────────────────

class BaseReport(ABC):
    """
    Tüm rapor sınıfları için soyut temel sınıf.
    Her rapor generate() metodunu implemente etmeli.
    """

    def _log(self):
        from backend.log import log
        return log

    @abstractmethod
    def generate(self, *args, **kwargs):
        """Raporu üret. True/False döner."""
        ...

    def _safe_generate(self, method, *args, **kwargs):
        """Hata yakalayarak generate çağrısı yapar."""
        try:
            return method(*args, **kwargs)
        except Exception as e:
            self._log().error(f"{self.__class__.__name__} hatası: {e}")
            return False


class BasePDFReport(BaseReport):
    """PDF raporlar için temel sınıf."""

    def _draw_header(self, c, proje_bilgileri: dict, baslik_text: str):
        """Her PDF sayfasına başlık çizer (pdf_export.pdf_baslik_ciz wrapper)."""
        from backend.pdf_export import pdf_baslik_ciz
        pdf_baslik_ciz(c, proje_bilgileri, baslik_text)

    def _generate_qr(self, proje_bilgileri: dict):
        """QR kod üretir (utils.qr_generator wrapper)."""
        from backend.utils.qr_generator import generate_qr_code
        try:
            return generate_qr_code(proje_bilgileri)
        except Exception:
            from backend.pdf_export import qr_kod_olustur
            return qr_kod_olustur(proje_bilgileri)


class BaseExcelReport(BaseReport):
    """Excel raporlar için temel sınıf."""

    def _make_border(self, color_hex: str = "CCCCCC"):
        """İnce kenarlık oluşturur."""
        from openpyxl.styles import Border, Side
        s = Side(style="thin", color=color_hex)
        return Border(left=s, right=s, top=s, bottom=s)

    def _make_fill(self, color_hex: str):
        """Düz renk dolgu oluşturur."""
        from openpyxl.styles import PatternFill
        return PatternFill("solid", fgColor=color_hex)

    def _make_font(self, bold=False, color="000000", size=10, name="Arial"):
        """Font oluşturur."""
        from openpyxl.styles import Font
        return Font(name=name, bold=bold, color=color, size=size)
