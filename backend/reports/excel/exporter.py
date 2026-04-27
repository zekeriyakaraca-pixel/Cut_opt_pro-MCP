"""
backend/reports/excel/exporter.py — Excel Rapor Dışa Aktarıcı
==============================================================
6 sayfalık kapsamlı Excel raporu üretir:
  1. Malzeme İhtiyaç Listesi
  2. Parça Döküm
  3. Kesim Planı
  4. Dashboard (özet metrikler)
  5. Grafikler (verimlilik, fire, ağırlık, maliyet)
  6. Maliyet Analizi
"""

from backend.reports.base import BaseExcelReport


class ExcelExporter(BaseExcelReport):
    """
    Kapsamlı Excel raporu üreticisi.

    Kullanım:
        exp = ExcelExporter()
        ok = exp.export(
            tum_sonuclar, stok_boylari, fire_payi,
            parcalar_data, "rapor.xlsx",
            proje_bilgileri, stok_data
        )
    """

    def generate(self, *args, **kwargs) -> bool:
        """export() metodunun BaseReport uyumlu alias'ı."""
        return self.export(*args, **kwargs)

    def export(self, tum_sonuclar, stok_boylari, fire_payi,
               parcalar_data, dosya_yolu: str,
               proje_bilgileri=None, stok_data=None) -> bool:
        """
        Excel raporu üretir ve dosyaya kaydeder.

        Args:
            tum_sonuclar:    {profil: [cubuk_dict, ...], ...}
            stok_boylari:    {profil: stok_boyu_mm, ...} veya int
            fire_payi:       Testere fire payı (mm)
            parcalar_data:   Parça listesi
            dosya_yolu:      Çıktı .xlsx dosya yolu
            proje_bilgileri: {"proje_ismi", "firma_ismi", ...} (opsiyonel)
            stok_data:       Stok kayıtları (fiyat bilgisi için, opsiyonel)

        Returns:
            True (başarılı) / False (hata)
        """
        from backend.excel_io import excel_export
        try:
            excel_export(
                tum_sonuclar, stok_boylari, fire_payi,
                parcalar_data, dosya_yolu, proje_bilgileri, stok_data
            )
            return True
        except Exception as e:
            self._log().error(f"ExcelExporter hatası: {e}")
            return False
