"""
backend/reports/txt — Metin Tabanlı Rapor Modülleri
=====================================================
Konsol/log çıktısı veya düz metin dosyası için raporlar:
- TxtCuttingReport  : Kesim planı özeti
- TxtMaterialReport : Malzeme ihtiyaç listesi
- TxtOperatorCard   : Operatör çalışma kartı

PDF/Excel kurulum gerektirmez — saf Python.
"""

from backend.reports.txt.cutting_report import TxtCuttingReport
from backend.reports.txt.material_report import TxtMaterialReport
from backend.reports.txt.operator_card import TxtOperatorCard

__all__ = ["TxtCuttingReport", "TxtMaterialReport", "TxtOperatorCard"]
