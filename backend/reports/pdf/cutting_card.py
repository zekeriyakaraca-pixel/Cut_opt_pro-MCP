"""
backend/reports/pdf/cutting_card.py — Operatör Kesim Kartı PDF
===============================================================
Her profil için operatöre yönelik kesim talimat kartı üretir.

İçerik:
- Çubuk başına Op.No, kesim ölçüleri, fire miktarı
- Görsel kesim şeması
- Toplam istatistikler (çubuk adedi, verimlilik %)
- QR kod (proje bilgisi)
"""

from backend.reports.base import BasePDFReport


class CuttingCardPDF(BasePDFReport):
    """
    Operatör kesim kartı PDF üreticisi.

    Kullanım:
        card = CuttingCardPDF()
        ok = card.generate(
            tum_sonuclar, stok_boylari, fire_payi,
            parcalar_data, proje_bilgileri, "kesim_karti.pdf"
        )
    """

    def generate(self, tum_sonuclar: dict, stok_boylari: dict,
                 fire_payi: int, parcalar_data: list,
                 proje_bilgileri: dict, dosya_yolu: str,
                 min_fire: int = 0) -> bool:
        """
        Kesim kartı PDF üretir.

        Args:
            tum_sonuclar:    {profil: [cubuk_dict, ...], ...}
            stok_boylari:    {profil: stok_boyu_mm, ...}
            fire_payi:       Testere fire payı (mm)
            parcalar_data:   Parça listesi
            proje_bilgileri: {"proje_ismi", "firma_ismi", ...}
            dosya_yolu:      Çıktı PDF dosya yolu
            min_fire:        Minimum fire eşiği (mm)

        Returns:
            True (başarılı) / False (hata)
        """
        from backend.pdf_export import pdf_kesim_karti_olustur
        return pdf_kesim_karti_olustur(
            tum_sonuclar, stok_boylari, fire_payi,
            parcalar_data, proje_bilgileri, dosya_yolu, min_fire
        )
