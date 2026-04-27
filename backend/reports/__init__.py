"""
backend/reports — Rapor Üretim Katmanı
========================================
Tüm rapor türleri için birleşik arayüz.

Kullanım:
    from backend.reports import generate_pdf_cutting_card
    from backend.reports import generate_excel_report
    from backend.reports import generate_txt_report
    from backend.reports.pdf import CuttingCardPDF, MaterialListPDF, VisualPlanPDF
    from backend.reports.excel import ExcelExporter, ExcelParser
    from backend.reports.txt import TxtCuttingReport, TxtMaterialReport, TxtOperatorCard
"""

from backend.reports.pdf import CuttingCardPDF, MaterialListPDF, VisualPlanPDF
from backend.reports.excel import ExcelExporter, ExcelParser
from backend.reports.txt import TxtCuttingReport, TxtMaterialReport, TxtOperatorCard


def generate_pdf_cutting_card(tum_sonuclar: dict, stok_boylari: dict,
                               fire_payi: int, parcalar_data: list,
                               proje_bilgileri: dict, dosya_yolu: str,
                               min_fire: int = 0) -> bool:
    """Operatör kesim kartı PDF üretir."""
    return CuttingCardPDF().generate(
        tum_sonuclar, stok_boylari, fire_payi,
        parcalar_data, proje_bilgileri, dosya_yolu, min_fire
    )


def generate_pdf_material_list(tum_sonuclar: dict, stok_boylari: dict,
                                parcalar_data: list, stok_data: list,
                                proje_bilgileri: dict, dosya_yolu: str) -> bool:
    """Malzeme listesi PDF üretir."""
    return MaterialListPDF().generate(
        tum_sonuclar, stok_boylari, parcalar_data,
        stok_data, proje_bilgileri, dosya_yolu
    )


def generate_pdf_visual_plan(profil: str, sonuc_listesi: list,
                              stok_boyu: int, proje_bilgileri: dict,
                              dosya_yolu: str) -> bool:
    """Görsel kesim planı PDF üretir."""
    return VisualPlanPDF().generate(
        profil, sonuc_listesi, stok_boyu, proje_bilgileri, dosya_yolu
    )


def generate_excel_report(tum_sonuclar, stok_boylari, fire_payi,
                           parcalar_data, dosya_yolu,
                           proje_bilgileri=None, stok_data=None) -> bool:
    """Kapsamlı Excel raporu üretir (6 sayfa)."""
    return ExcelExporter().export(
        tum_sonuclar, stok_boylari, fire_payi,
        parcalar_data, dosya_yolu, proje_bilgileri, stok_data
    )


def parse_excel_parts(filepath: str) -> list:
    """Excel'den parça listesi okur."""
    return ExcelParser().parse(filepath)


__all__ = [
    # Sınıflar
    "CuttingCardPDF", "MaterialListPDF", "VisualPlanPDF",
    "ExcelExporter", "ExcelParser",
    "TxtCuttingReport", "TxtMaterialReport", "TxtOperatorCard",
    # Fonksiyonlar
    "generate_pdf_cutting_card", "generate_pdf_material_list",
    "generate_pdf_visual_plan", "generate_excel_report", "parse_excel_parts",
]
