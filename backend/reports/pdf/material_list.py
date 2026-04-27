"""
backend/reports/pdf/material_list.py — Malzeme Listesi PDF
===========================================================
Satın alma / sipariş amaçlı malzeme listesi raporu üretir.

İçerik:
- Profil bazlı malzeme ihtiyacı (adet, toplam m, kg)
- Stok durumu karşılaştırması (yeşil=stokta, kırmızı=eksik)
- Toplam ağırlık ve maliyet (fiyat tanımlıysa)
- QR kod (proje bilgisi)
"""

from backend.reports.base import BasePDFReport


class MaterialListPDF(BasePDFReport):
    """
    Malzeme listesi PDF üreticisi.

    Kullanım:
        mat = MaterialListPDF()
        ok = mat.generate(
            tum_sonuclar, stok_boylari, parcalar_data,
            stok_data, proje_bilgileri, "malzeme.pdf"
        )
    """

    def generate(self, tum_sonuclar: dict, stok_boylari: dict,
                 parcalar_data: list, stok_data: list,
                 proje_bilgileri: dict, dosya_yolu: str) -> bool:
        """
        Malzeme listesi PDF üretir.

        Args:
            tum_sonuclar:    {profil: [cubuk_dict, ...], ...}
            stok_boylari:    {profil: stok_boyu_mm, ...}
            parcalar_data:   Parça listesi
            stok_data:       Stok kayıtları (fiyat/adet bilgisi için)
            proje_bilgileri: {"proje_ismi", "firma_ismi", ...}
            dosya_yolu:      Çıktı PDF dosya yolu

        Returns:
            True (başarılı) / False (hata)
        """
        from backend.pdf_export import pdf_malzeme_listesi_olustur
        return pdf_malzeme_listesi_olustur(
            tum_sonuclar, stok_boylari, parcalar_data,
            stok_data, proje_bilgileri, dosya_yolu
        )
