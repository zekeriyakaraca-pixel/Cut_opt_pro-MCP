"""
backend/core/business/batch_service.py — Toplu İşlem Servisi
=============================================================
Qt-free business logic - Toplu veri import/export ve işlemleri.

Özellikler:
- CSV okuma
- Excel okuma
- Batch validation
- Bulk delete
"""

import csv
import os
from typing import Tuple, List, Dict


class BatchService:
    """Toplu işlem servisi (Qt-free)"""

    def csv_oku(self, yol: str, tip: str = "stok") -> Tuple[List[dict], List[str]]:
        """
        CSV dosyasını okur ve parse eder.

        Args:
            yol: CSV dosya yolu
            tip: "stok" veya "parca"

        Returns:
            (satırlar, hatalar) tuple
        """
        if not os.path.exists(yol):
            return [], [f"Dosya bulunamadı: {yol}"]

        satirlar = []
        hatalar = []

        try:
            with open(yol, 'r', encoding='utf-8-sig', errors='replace') as f:
                reader = csv.DictReader(f)

                for satir_no, row in enumerate(reader, start=2):  # Header satır 1
                    try:
                        if tip == "stok":
                            satir = self._parse_stok_row(row)
                        else:  # parca
                            satir = self._parse_parca_row(row)

                        satirlar.append(satir)

                    except ValueError as e:
                        hatalar.append(f"Satır {satir_no}: {e}")

        except Exception as e:
            hatalar.append(f"Dosya okuma hatası: {e}")

        return satirlar, hatalar

    def excel_oku(self, yol: str, tip: str = "stok") -> Tuple[List[dict], List[str]]:
        """
        Excel dosyasını okur (mevcut parse_xlsx kullanarak).

        Args:
            yol: Excel dosya yolu
            tip: "stok" veya "parca"

        Returns:
            (satırlar, hatalar) tuple
        """
        if tip == "parca":
            try:
                from backend.excel_io import parse_xlsx
                return parse_xlsx(yol), []
            except Exception as e:
                return [], [f"Excel okuma hatası: {e}"]

        # Stok için henüz Excel desteği yok
        return [], ["Stok için Excel import henüz desteklenmiyor"]

    def validate_batch(self, rows: list, tip: str) -> Tuple[List[dict], List[str]]:
        """
        Toplu verileri doğrular.

        Args:
            rows: Veri satırları
            tip: "stok" veya "parca"

        Returns:
            (geçerli_satırlar, hatalar) tuple
        """
        from backend.dogrula import stok_dogrula, parca_dogrula

        gecerli = []
        hatalar = []

        for i, row in enumerate(rows, start=1):
            if tip == "stok":
                row_hatalar = stok_dogrula(row)
            else:
                row_hatalar = parca_dogrula(row, [], [])

            # Sadece uyarı olanları kabul et (⚠ ile başlayanlar)
            ciddi_hatalar = [h for h in row_hatalar if not h.startswith("⚠")]

            if ciddi_hatalar:
                hatalar.append(f"Satır {i}: " + "; ".join(ciddi_hatalar))
            else:
                gecerli.append(row)

        return gecerli, hatalar

    def bulk_delete_indices(self, data_list: list, indices: List[int]) -> list:
        """
        Belirtilen index'lerdeki öğeleri siler.

        Args:
            data_list: Veri listesi
            indices: Silinecek index'ler

        Returns:
            Silinen öğelerin listesi (undo için)
        """
        # Büyükten küçüğe sırala (index kayması olmasın)
        sorted_indices = sorted(set(indices), reverse=True)

        silinen = []
        for idx in sorted_indices:
            if 0 <= idx < len(data_list):
                silinen.append((idx, data_list.pop(idx)))

        # Undo için orijinal sıraya göre döndür
        silinen.reverse()
        return silinen

    def _parse_stok_row(self, row: dict) -> dict:
        """CSV satırını stok dict'ine dönüştürür."""
        cinsi = row.get("cinsi", row.get("profil", "")).strip()
        if not cinsi:
            raise ValueError("Profil cinsi boş")

        try:
            stok_boyu = int(float(row.get("stok_boyu", row.get("boy", 6000))))
            adet = int(float(row.get("adet", 1)))
            fiyat_m = float(row.get("fiyat_m", row.get("fiyat", 0.0)))
        except ValueError as e:
            raise ValueError(f"Sayısal değer hatası: {e}")

        return {
            "cinsi": cinsi,
            "stok_boyu": stok_boyu,
            "adet": adet,
            "kalite": row.get("kalite", "S235JR").strip() or "S235JR",
            "fiyat_m": fiyat_m,
            "notlar": row.get("notlar", "").strip(),
            "tarih": ""  # Controller ekleyecek
        }

    def _parse_parca_row(self, row: dict) -> dict:
        """CSV satırını parça dict'ine dönüştürür."""
        poz = row.get("poz", "").strip()
        cinsi = row.get("cinsi", row.get("profil", "")).strip()

        if not poz:
            raise ValueError("Poz numarası boş")
        if not cinsi:
            raise ValueError("Profil cinsi boş")

        try:
            uzunluk = int(float(row.get("uzunluk", row.get("boy", 0))))
            adet = int(float(row.get("adet", 1)))
        except ValueError as e:
            raise ValueError(f"Sayısal değer hatası: {e}")

        return {
            "poz": poz,
            "cinsi": cinsi,
            "uzunluk": uzunluk,
            "adet": adet,
            "kalite": row.get("kalite", "S235JR").strip() or "S235JR"
        }
