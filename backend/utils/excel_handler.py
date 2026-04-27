"""
Excel Import/Export Handler

Excel dosyalarından parça listesi okuma ve stok verisi yönetimi.

Özellikler:
- Parça listesi import (xlsx)
- Stok verisi import/export (xlsx)
- Profil normalizasyonu ve validation
- Otomatik tip dönüşümleri

Kullanım:
    from backend.utils.excel_handler import parse_parca_xlsx

    parcalar = parse_parca_xlsx("parca_listesi.xlsx")
    for p in parcalar:
        print(f"{p['poz']}: {p['cinsi']} x {p['uzunluk']}mm ({p['adet']} adet)")
"""

import logging
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import List, Dict, Any, Optional

from backend.config import PROFIL_STANDARTLARI, PROFIL_DB, normalize_kod, _PROFIL_DB_NORM


def _log():
    """Lazy log import (circular dependency önlemi)"""
    from backend.log import log
    return log


def parse_parca_xlsx(filepath: str) -> List[Dict[str, Any]]:
    """
    Parça listesi Excel dosyasını okur.

    Beklenen Excel sütun yapısı:
        A: Poz numarası
        B: Profil cinsi (IPE200, HEA240, vb.)
        D: Uzunluk (mm)
        E: Adet
        F: Kalite (opsiyonel, varsayılan: S235JR)

    NOT: C sütunu BOŞ olmalı (bu şekilde parça listesi formatı tanınır)

    Args:
        filepath: Excel dosya yolu (.xlsx)

    Returns:
        List[Dict]: Parça listesi
            Her eleman: {
                "poz": str,
                "cinsi": str,
                "uzunluk": int,
                "adet": int,
                "kalite": str
            }

    Raises:
        RuntimeError: Excel okuma hatası

    Example:
        >>> parcalar = parse_parca_xlsx("malzeme_listesi.xlsx")
        >>> len(parcalar)
        42
        >>> parcalar[0]
        {'poz': 'A1', 'cinsi': 'IPE200', 'uzunluk': 2500, 'adet': 8, 'kalite': 'S235JR'}
    """
    results = []
    try:
        with zipfile.ZipFile(filepath, "r") as z:
            # Shared strings okuma
            ss_xml = z.read("xl/sharedStrings.xml")
            ss_root = ET.fromstring(ss_xml)
            ns = {"ns": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            strings = []
            for si in ss_root.findall("ns:si", ns):
                t = si.find(".//ns:t", ns)
                strings.append(t.text if t is not None and t.text else "")

            # Sheet1 okuma
            sheet_xml = z.read("xl/worksheets/sheet1.xml")
            sheet_root = ET.fromstring(sheet_xml)

            for row in sheet_root.findall(".//ns:row", ns):
                row_data = {}
                for c in row.findall("ns:c", ns):
                    ref = c.get("r")
                    col = "".join(filter(str.isalpha, ref))
                    t_attr = c.get("t")
                    v_el = c.find("ns:v", ns)
                    if v_el is not None:
                        val = strings[int(v_el.text)] if t_attr == "s" else v_el.text
                        row_data[col] = val

                # Parça listesi formatı: A, B, D, E dolu, C boş
                if ("A" in row_data and "B" in row_data and
                        "C" not in row_data and "D" in row_data and "E" in row_data):

                    cinsi_ham = str(row_data["B"]).strip()

                    # Profil normalizasyonu
                    cinsi_norm = normalize_kod(cinsi_ham)

                    # Veritabanında karşılığı varsa orijinal DB kodunu kullan
                    profil_kaydı = _PROFIL_DB_NORM.get(cinsi_norm)
                    cinsi = profil_kaydı["kod"] if profil_kaydı else cinsi_ham

                    # Profil validasyonu (Artık her şeyi kabul ediyor, sadece veritabanı eşleşmesi için kontrol ediyor)
                    found_in_db = cinsi_norm in _PROFIL_DB_NORM
                    
                    if not found_in_db:
                        # Benzer profil ara
                        from backend.config import find_closest_profil
                        öneri = find_closest_profil(cinsi_ham)
                        if öneri:
                            _log().info(f"Excel: '{cinsi_ham}' için yakın eşleşme bulundu: '{öneri}'")
                            # Kullanıcı 'içeri aktarılsın' dediği için önerilen kodu değil, 
                            # orijinal kodu kullanıyoruz (ağırlık 0 olacak ama veri korunacak)
                            # Ancak içe aktarma sonrasında ağırlık hesaplanamayacağı uyarısı verilecek.
                            pass

                    # Her durumda içeri aktar
                    kabul_et = True

                    if kabul_et:
                        try:
                            results.append({
                                "poz": row_data["A"],
                                "cinsi": cinsi,
                                "uzunluk": int(float(row_data["D"])),
                                "adet": int(float(row_data["E"])),
                                "kalite": row_data.get("F", "S235JR"),
                            })
                        except Exception as e:
                            _log().warning(f"parse_parca_xlsx satır atlandı: {e}")
                            pass

    except Exception as e:
        _log().error(f"parse_parca_xlsx hatası '{filepath}': {e}")
        raise RuntimeError(f"Excel okuma hatası: {e}")

    return results


def load_stok_from_excel(dosya_yolu: str) -> List[Dict[str, Any]]:
    """
    Herhangi bir Excel dosyasından stok satırlarını okur.

    Beklenen sütun yapısı:
        Col 1: Profil cinsi
        Col 2: Stok boyu (mm)
        Col 3: Adet
        Col 4: Kalite
        Col 5: Tarih
        Col 6: Notlar
        Col 7: Birim fiyat (TL/m) - opsiyonel

    Args:
        dosya_yolu: Excel dosya yolu

    Returns:
        List[Dict]: Stok listesi (dict formatında)

    Raises:
        RuntimeError: Excel okuma hatası

    Example:
        >>> from openpyxl import Workbook
        >>> # ... Excel oluştur ...
        >>> stoklar = load_stok_from_excel("stok.xlsx")
    """
    from openpyxl import load_workbook

    try:
        wb = load_workbook(dosya_yolu, data_only=True)
        ws = wb.active
        stok = []

        for row in ws.iter_rows(min_row=2, values_only=True):
            if row[0] is None or str(row[0]).strip() == "":
                continue
            try:
                fiyat_m = 0.0
                if len(row) > 6 and row[6] and isinstance(row[6], (int, float)):
                    fiyat_m = float(row[6])

                stok.append({
                    "cinsi": str(row[0]).strip(),
                    "stok_boyu": int(float(str(row[1]))),
                    "adet": int(float(str(row[2]))),
                    "kalite": str(row[3]).strip() if row[3] else "S235JR",
                    "tarih": str(row[4]).strip() if row[4] else datetime.now().strftime("%d.%m.%Y"),
                    "notlar": str(row[5]).strip() if len(row) > 5 and row[5] else "",
                    "fiyat_m": fiyat_m,
                })
            except Exception as e:
                _log().debug(f"Excel satır atlandı: {e}")
                pass

        return stok
    except Exception as e:
        _log().error(f"load_stok_from_excel hatası [{dosya_yolu}]: {e}")
        raise RuntimeError(f"stok.xlsx okunurken hata: {e}")


def save_stok_to_excel(stok_listesi: List[Dict[str, Any]], dosya_yolu: str) -> None:
    """
    Stok listesini Excel dosyasına kaydeder.

    Args:
        stok_listesi: Stok listesi (dict formatında)
        dosya_yolu: Hedef Excel dosya yolu

    Example:
        >>> stoklar = [
        ...     {"cinsi": "IPE200", "stok_boyu": 6000, "adet": 10, "kalite": "S235JR", ...}
        ... ]
        >>> save_stok_to_excel(stoklar, "stok_yeni.xlsx")
    """
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    thin = Side(style="thin", color="CCCCCC")

    def bd():
        return Border(left=thin, right=thin, top=thin, bottom=thin)

    def ct():
        return Alignment(horizontal="center", vertical="center")

    wb = Workbook()
    ws = wb.active
    ws.title = "Stok"
    ws.sheet_view.showGridLines = False

    # Başlık satırı
    basliklar = ["Profil Cinsi", "Stok Boyu (mm)", "Adet", "Kalite", "Tarih", "Notlar", "Birim Fiyat (TL/m)"]
    genislikler = [20, 16, 10, 12, 14, 30, 18]

    for ci, (b, g) in enumerate(zip(basliklar, genislikler), 1):
        c = ws.cell(row=1, column=ci, value=b)
        c.font = Font(name="Arial", bold=True, color="FFFFFF", size=10)
        c.fill = PatternFill("solid", start_color="2d7dd2", fgColor="2d7dd2")
        c.alignment = ct()
        c.border = bd()
        ws.column_dimensions[get_column_letter(ci)].width = g

    ws.row_dimensions[1].height = 24

    # Veri satırları
    for ri, s in enumerate(stok_listesi, 2):
        bg = "f0f4f8" if ri % 2 == 0 else "FFFFFF"
        vals = [
            s.get("cinsi", ""),
            s.get("stok_boyu", ""),
            s.get("adet", ""),
            s.get("kalite", "S235JR"),
            s.get("tarih", ""),
            s.get("notlar", ""),
            s.get("fiyat_m", 0) if s.get("fiyat_m", 0) > 0 else "",
        ]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(row=ri, column=ci, value=v)
            c.font = Font(name="Arial", size=9)
            c.fill = PatternFill("solid", start_color=bg, fgColor=bg)
            c.alignment = ct()
            c.border = bd()
        ws.row_dimensions[ri].height = 20

    # Bilgilendirme satırı
    info_row = len(stok_listesi) + 3
    ws.merge_cells(f"A{info_row}:G{info_row}")
    c = ws.cell(
        row=info_row,
        column=1,
        value="Bu dosyayı Excel ile düzenleyebilirsiniz. Program açıkken 'Excel'den Yükle' butonuna basın."
    )
    c.font = Font(name="Arial", size=8, italic=True, color="888888")
    c.alignment = Alignment(horizontal="left", vertical="center")

    wb.save(dosya_yolu)
    _log().info(f"Stok Excel'e kaydedildi: {dosya_yolu}")
