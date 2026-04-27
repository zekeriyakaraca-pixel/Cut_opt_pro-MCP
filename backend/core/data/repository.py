"""
Repository Pattern Implementation for Data Access Layer

Bu modül, veri erişim katmanını (data access layer) soyutlar ve
tüm dosya işlemlerini merkezi olarak yönetir.

Repository Pattern Avantajları:
- Veri kaynağından bağımsız kod (testability)
- Merkezi veri erişim kontrolü
- Tutarlı hata yönetimi
- Kolay cache/optimization entegrasyonu

Kullanım:
    repo = DataRepository(proje_dir)
    proje_data = repo.load()
    repo.save(proje_data)
    repo.sync()  # JSON + Excel birlikte kaydet
"""

import json
import logging
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List

from backend.core.data.models import ProjeData, StokItem, ParcaItem


class DataRepository:
    """
    Proje verilerinin dosya sisteminde saklanması ve yüklenmesi için
    Repository Pattern implementasyonu.

    Bu sınıf:
    - JSON veri dosyası okuma/yazma
    - Excel stok dosyası entegrasyonu
    - Hata toleransı ve veri bütünlüğü
    - Atomik yazma işlemleri (temp→rename)

    Attributes:
        proje_dir: Proje klasör yolu
        json_path: stok_data.json dosya yolu
        excel_path: stok.xlsx dosya yolu
    """

    def __init__(self, proje_dir: str):
        """
        Repository'yi bir proje dizini için başlatır.

        Args:
            proje_dir: Proje dosyalarının bulunduğu dizin yolu
        """
        self.proje_dir = proje_dir
        self.json_path = os.path.join(proje_dir, "stok_data.json")
        self.excel_path = os.path.join(proje_dir, "stok.xlsx")

        # Log için lazy import (circular dependency önlemi)
        self._logger: Optional[logging.Logger] = None

    @property
    def logger(self) -> logging.Logger:
        """Lazy logger initialization"""
        if self._logger is None:
            from backend.log import log
            self._logger = log
        return self._logger

    def load(self) -> ProjeData:
        """
        Proje verilerini yükler.

        Yükleme sırası:
        1. JSON dosyasından veriyi oku
        2. Excel varsa stok verilerini güncelle (Excel priority)
        3. Hata durumunda varsayılan boş proje döner

        Returns:
            ProjeData: Yüklenen proje verisi

        Raises:
            Herhangi bir hata durumunda exception fırlatmaz,
            varsayılan boş ProjeData döner ve hata loglanır.
        """
        # JSON verisi yükle
        if os.path.exists(self.json_path):
            try:
                with open(self.json_path, "r", encoding="utf-8") as f:
                    data_dict = json.load(f)
                proje_data = ProjeData.from_dict(data_dict)
                self.logger.info(
                    f"Veri yüklendi: {len(proje_data.stok)} stok, "
                    f"{len(proje_data.parcalar)} parça"
                )
            except json.JSONDecodeError as e:
                self.logger.error(f"JSON bozuk — varsayılan veri: {e}")
                proje_data = ProjeData()
            except Exception as e:
                self.logger.error(f"Veri okunamadı — varsayılan veri: {e}")
                proje_data = ProjeData()
        else:
            self.logger.info("Veri dosyası yok — yeni veritabanı oluşturuldu")
            proje_data = ProjeData()

        # Excel stok verisi varsa onu tercih et
        if os.path.exists(self.excel_path):
            try:
                stok_excel = self._load_stok_from_excel(self.excel_path)
                if stok_excel:
                    proje_data.stok = stok_excel
                    self.logger.info(
                        f"stok.xlsx'ten {len(stok_excel)} stok satırı yüklendi"
                    )
            except Exception as e:
                self.logger.warning(
                    f"stok.xlsx okunamadı, JSON stoku kullanılıyor: {e}"
                )

        return proje_data

    def save(self, proje_data: ProjeData) -> None:
        """
        Proje verisini JSON dosyasına kaydeder.

        Atomik yazma stratejisi:
        1. Geçici dosyaya yaz
        2. Atomik rename yap (crash-safe)

        Args:
            proje_data: Kaydedilecek proje verisi

        Raises:
            OSError: Dosya yazma hatası
            json.JSONEncodeError: JSON serileştirme hatası
        """
        try:
            # Dizin yoksa oluştur
            os.makedirs(self.proje_dir, exist_ok=True)

            # Aynı disk bölümünde geçici dosya oluştur
            fd, tmp_path = tempfile.mkstemp(
                dir=self.proje_dir,
                suffix=".tmp",
                prefix="stok_data_"
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    data_dict = proje_data.to_dict()
                    json.dump(data_dict, f, ensure_ascii=False, indent=2)

                # Atomik rename
                os.replace(tmp_path, self.json_path)

                self.logger.debug(
                    f"Veri kaydedildi: {len(proje_data.stok)} stok, "
                    f"{len(proje_data.parcalar)} parça"
                )
            except Exception:
                # Temp dosya temizliği
                try:
                    os.unlink(tmp_path)
                except Exception:
                    pass
                raise
        except Exception as e:
            self.logger.error(f"save hatası: {e}")
            raise

    def sync(self, proje_data: ProjeData) -> None:
        """
        JSON ve Excel dosyalarını birlikte günceller.

        İlk önce JSON kaydedilir (kritik veri), sonra Excel.
        Excel yazma hatası JSON kaydını etkilemez.

        Args:
            proje_data: Kaydedilecek proje verisi
        """
        # Önce JSON'u kaydet
        self.save(proje_data)

        # Excel'i kaydetmeyi dene (opsiyonel)
        try:
            self._save_stok_to_excel(proje_data.stok)
        except Exception as e:
            self.logger.warning(f"stok.xlsx yazma hatası (JSON kaydedildi): {e}")

    def _load_stok_from_excel(self, dosya_yolu: str) -> List[StokItem]:
        """
        Excel dosyasından stok verilerini okur.

        Args:
            dosya_yolu: Excel dosya yolu

        Returns:
            List[StokItem]: Okunan stok listesi

        Raises:
            RuntimeError: Excel okuma hatası
        """
        from openpyxl import load_workbook

        wb = load_workbook(dosya_yolu, data_only=True)
        ws = wb.active
        stok = []

        for row in ws.iter_rows(min_row=2, values_only=True):
            if row[0] is None:
                continue
            try:
                stok_item = StokItem(
                    cinsi=str(row[0]).strip(),
                    stok_boyu=int(float(str(row[1]))),
                    adet=int(float(str(row[2]))),
                    kalite=str(row[3]).strip() if row[3] else "S235JR",
                    tarih=str(row[4]).strip() if row[4] else datetime.now().strftime("%d.%m.%Y"),
                    notlar=str(row[5]).strip() if len(row) > 5 and row[5] else "",
                    fiyat_m=float(row[6]) if len(row) > 6 and row[6] and isinstance(row[6], (int, float)) else 0.0,
                )
                stok.append(stok_item)
            except Exception as e:
                # Bozuk satırları atla
                self.logger.debug(f"Excel satır atlandı: {e}")
                pass

        return stok

    def _save_stok_to_excel(self, stok_listesi: List[StokItem]) -> None:
        """
        Stok listesini Excel dosyasına kaydeder.

        Args:
            stok_listesi: Kaydedilecek stok listesi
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
        for ri, stok_item in enumerate(stok_listesi, 2):
            bg = "f0f4f8" if ri % 2 == 0 else "FFFFFF"
            vals = [
                stok_item.cinsi,
                stok_item.stok_boyu,
                stok_item.adet,
                stok_item.kalite,
                stok_item.tarih,
                stok_item.notlar,
                stok_item.fiyat_m if stok_item.fiyat_m > 0 else "",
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

        wb.save(self.excel_path)

    def exists(self) -> bool:
        """Proje verisi mevcut mu?"""
        return os.path.exists(self.json_path)

    def is_empty(self) -> bool:
        """Proje verisi boş mu? (stok ve parça yoksa)"""
        if not self.exists():
            return True
        try:
            proje_data = self.load()
            return len(proje_data.stok) == 0 and len(proje_data.parcalar) == 0
        except Exception:
            return True


# ─────────────────────────────────────────────
#  YÜKSEKLEBELEKLİ REPOSITORY FONKSİYONLARI
# ─────────────────────────────────────────────

def create_repository(proje_dir: str) -> DataRepository:
    """
    Repository oluşturur (factory function).

    Args:
        proje_dir: Proje dizin yolu

    Returns:
        DataRepository: Oluşturulan repository instance
    """
    return DataRepository(proje_dir)
