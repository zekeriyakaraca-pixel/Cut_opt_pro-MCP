"""
backend/reports/excel/parser.py — Excel Parça Listesi Okuyucu
==============================================================
Excel (.xlsx) dosyasından parça listesi okur.

Beklenen sütun formatı:
  A = poz (pozisyon numarası)
  B = cinsi (profil kodu, örn. IPE200)
  D = uzunluk (mm cinsinden)
  E = adet
  F = kalite (opsiyonel, default: S235JR)

Profil kodları otomatik normalize edilir (IPE 200 → IPE200).
"""

from backend.reports.base import BaseExcelReport


class ExcelParser(BaseExcelReport):
    """
    Excel parça listesi okuyucu.

    Kullanım:
        parser = ExcelParser()
        parcalar = parser.parse("malzeme_listesi.xlsx")
        # [{"poz": "A1", "cinsi": "IPE200", "uzunluk": 2500, "adet": 3, "kalite": "S235JR"}, ...]
    """

    def generate(self, *args, **kwargs) -> bool:
        """BaseReport uyumu için — parse() kullanın."""
        raise NotImplementedError("ExcelParser için generate() değil parse() kullanın.")

    def parse(self, filepath: str) -> list:
        """
        Excel dosyasından parça listesi okur.

        Args:
            filepath: .xlsx dosya yolu

        Returns:
            [{"poz", "cinsi", "uzunluk", "adet", "kalite"}, ...]

        Raises:
            RuntimeError: Dosya okunamadığında
        """
        from backend.excel_io import parse_xlsx
        return parse_xlsx(filepath)
