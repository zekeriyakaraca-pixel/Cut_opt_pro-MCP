"""
backend/reports/excel/styles.py — Excel Stil Sabitleri
=======================================================
Excel raporlarında kullanılan renk, font ve stil sabitleri.
Merkezi tanımlama ile tüm Excel raporları tutarlı görünür.
"""

from openpyxl.styles import Font, PatternFill, Alignment, Border, Side


# ─────────────────────────────────────────────
#  RENK SABİTLERİ
# ─────────────────────────────────────────────

class Colors:
    """Excel rapor renk paleti."""
    HEADER_DARK     = "151a1e"    # Koyu başlık arka planı
    ACCENT_BLUE     = "2d7dd2"    # Ana mavi (başlık satırları)
    ACCENT_BLUE_LT  = "dbeeff"    # Açık mavi (alternatif satır)
    GREEN_LIGHT     = "e0f5ec"    # Yeşil arka plan (iyi verimlilik)
    RED_ACCENT      = "e05252"    # Kırmızı vurgu (kötü verimlilik)
    RED_LIGHT       = "fdeaea"    # Açık kırmızı arka plan
    DARK_GRAY       = "2e3740"    # Koyu gri metin
    LIGHT_GRAY      = "f0f4f8"    # Açık gri (alternatif satır)
    WHITE           = "FFFFFF"    # Beyaz
    BORDER_GRAY     = "CCCCCC"    # Kenarlık rengi
    ORANGE_LIGHT    = "fff3cd"    # Açık turuncu (orta verimlilik)


# ─────────────────────────────────────────────
#  VERİMLİLİK EŞİKLERİ
# ─────────────────────────────────────────────

class EfficiencyThresholds:
    """Verimlilik renk kodlama eşikleri."""
    HIGH   = 95    # >= 95% → yeşil
    MEDIUM = 85    # >= 85% → turuncu
    LOW    = 0     # <  85% → kırmızı


# ─────────────────────────────────────────────
#  STİL YARDIMCI FONKSİYONLARI
# ─────────────────────────────────────────────

def make_border(color: str = Colors.BORDER_GRAY) -> Border:
    """İnce kenarlık oluşturur."""
    s = Side(style="thin", color=color)
    return Border(left=s, right=s, top=s, bottom=s)


def make_fill(color_hex: str) -> PatternFill:
    """Düz renk dolgu oluşturur."""
    return PatternFill("solid", fgColor=color_hex)


def make_font(bold: bool = False, color: str = "000000",
              size: int = 10, name: str = "Arial") -> Font:
    """Font oluşturur."""
    return Font(name=name, bold=bold, color=color, size=size)


def make_align(horizontal: str = "left",
               vertical: str = "center",
               wrap: bool = False) -> Alignment:
    """Hizalama oluşturur."""
    return Alignment(horizontal=horizontal, vertical=vertical, wrap_text=wrap)


# ─────────────────────────────────────────────
#  HAZIR STİL SETLERİ
# ─────────────────────────────────────────────

class Styles:
    """Sık kullanılan hazır stil kombinasyonları."""

    @staticmethod
    def header_cell():
        """Koyu mavi başlık hücresi stilleri."""
        return {
            "font":   make_font(bold=True, color=Colors.WHITE, size=10),
            "fill":   make_fill(Colors.ACCENT_BLUE),
            "align":  make_align("center"),
            "border": make_border(),
        }

    @staticmethod
    def title_cell():
        """Çok koyu başlık (tablo başı) stilleri."""
        return {
            "font":   make_font(bold=True, color=Colors.WHITE, size=12),
            "fill":   make_fill(Colors.HEADER_DARK),
            "align":  make_align("center"),
            "border": make_border(),
        }

    @staticmethod
    def data_cell_even():
        """Çift satır (açık gri arka plan) stilleri."""
        return {
            "font":   make_font(size=9),
            "fill":   make_fill(Colors.LIGHT_GRAY),
            "align":  make_align(),
            "border": make_border(),
        }

    @staticmethod
    def data_cell_odd():
        """Tek satır (beyaz arka plan) stilleri."""
        return {
            "font":   make_font(size=9),
            "fill":   make_fill(Colors.WHITE),
            "align":  make_align(),
            "border": make_border(),
        }

    @staticmethod
    def total_cell():
        """Toplam satırı stilleri."""
        return {
            "font":   make_font(bold=True, size=10),
            "fill":   make_fill(Colors.ACCENT_BLUE_LT),
            "align":  make_align("right"),
            "border": make_border(),
        }

    @staticmethod
    def efficiency_cell(value: float):
        """Verimlilik değerine göre renkli hücre stilleri."""
        if value >= EfficiencyThresholds.HIGH:
            fill_color = Colors.GREEN_LIGHT
        elif value >= EfficiencyThresholds.MEDIUM:
            fill_color = Colors.ORANGE_LIGHT
        else:
            fill_color = Colors.RED_LIGHT
        return {
            "font":   make_font(bold=True, size=9),
            "fill":   make_fill(fill_color),
            "align":  make_align("center"),
            "border": make_border(),
        }
