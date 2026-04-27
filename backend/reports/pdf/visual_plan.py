"""
backend/reports/pdf/visual_plan.py — Görsel Kesim Planı PDF
============================================================
Tek profil için renkli görsel kesim planı üretir.

İçerik:
- Her çubuk için renkli kesim blokları (pozisyon bazlı)
- Normalize edilmiş cetvel (en uzun stok boyuna göre)
- Fire alanları kırmızı gösterilir
- Renk açıklaması (legend)
- Sayfa başına maks 20 çubuk
"""

from backend.reports.base import BasePDFReport


class VisualPlanPDF(BasePDFReport):
    """
    Görsel kesim planı PDF üreticisi.

    Kullanım:
        vp = VisualPlanPDF()
        ok = vp.generate(
            "IPE200", sonuc_listesi, 6000,
            proje_bilgileri, "gorsel_plan.pdf"
        )
    """

    def generate(self, profil: str, sonuc_listesi: list,
                 stok_boyu: int, proje_bilgileri: dict,
                 dosya_yolu: str) -> bool:
        """
        Görsel kesim planı PDF üretir.

        Args:
            profil:          Profil kodu (örn. "IPE200")
            sonuc_listesi:   [cubuk_dict, ...] — tek profil sonuçları
            stok_boyu:       Stok çubuğu uzunluğu (mm)
            proje_bilgileri: {"proje_ismi", "firma_ismi", ...}
            dosya_yolu:      Çıktı PDF dosya yolu

        Returns:
            True (başarılı) / False (hata)
        """
        from backend.pdf_export import pdf_gorsel_kesim_plani
        return pdf_gorsel_kesim_plani(
            profil, sonuc_listesi, stok_boyu,
            proje_bilgileri, dosya_yolu
        )
