"""
backend/reports/excel — Excel Rapor Modülleri
==============================================
İki Excel rapor bileşeni:
- ExcelExporter : 6 sayfalık kapsamlı Excel raporu
- ExcelParser   : Excel'den parça listesi okuma

Geriye uyumluluk: Bu sınıflar backend.excel_io
fonksiyonlarını kullanır.
"""

from backend.reports.excel.exporter import ExcelExporter
from backend.reports.excel.parser import ExcelParser

__all__ = ["ExcelExporter", "ExcelParser"]
