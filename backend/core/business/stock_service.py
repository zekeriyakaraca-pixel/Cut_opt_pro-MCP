"""
Stock Management Service

Stok yönetimi iş mantığını içerir.

Sorumluluklar:
- Stok ekleme/silme/güncelleme
- Stok doğrulama
- Excel import/export
- Stok sorgulama

Kullanım:
    from backend.core.data.repository import DataRepository

    repo = DataRepository(proje_dir)
    service = StockService(repo)

    # Stok ekle
    stok = StokItem(cinsi="IPE200", stok_boyu=6000, adet=10)
    service.add_stock(stok)

    # Değişiklikleri kaydet
    service.sync()
"""

import logging
from typing import Optional, List

from backend.core.data.models import StokItem, ProjeData
from backend.core.data.validators import validate_stok
from backend.core.data.repository import DataRepository


class StockService:
    """
    Stok yönetimi servisi.

    Bu servis:
    - Repository üzerinden veri erişimi
    - Stok iş kurallarını uygular
    - Validation sağlar
    - Değişiklikleri koordine eder

    Attributes:
        repository: Veri erişim katmanı
        _proje_data: Bellek içi proje verisi (cache)
    """

    def __init__(self, repository: DataRepository):
        """
        Stock Service'i başlatır.

        Args:
            repository: DataRepository instance
        """
        self.repository = repository
        self._proje_data: Optional[ProjeData] = None

        # Lazy logger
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
        Proje verisini yükler ve cache'e alır.

        Returns:
            ProjeData: Yüklenen proje verisi
        """
        self._proje_data = self.repository.load()
        return self._proje_data

    def get_stock_list(self) -> List[StokItem]:
        """
        Stok listesini döner.

        Returns:
            List[StokItem]: Stok listesi
        """
        if self._proje_data is None:
            self.load()
        return self._proje_data.stok

    def add_stock(self, stok: StokItem, *, strict: bool = True) -> None:
        """
        Yeni stok ekler.

        Args:
            stok: Eklenecek stok
            strict: True ise validation hataları exception fırlatır

        Raises:
            ValueError: Validation hatası (strict=True ise)

        Example:
            >>> service = StockService(repo)
            >>> service.load()
            >>> stok = StokItem(cinsi="IPE200", stok_boyu=6000, adet=10)
            >>> service.add_stock(stok)
            >>> service.sync()  # Değişiklikleri kaydet
        """
        if self._proje_data is None:
            self.load()

        # Validation
        errors = validate_stok(stok, strict=strict)
        if errors and strict:
            raise ValueError(f"Stok validation hatası: {'; '.join(errors)}")

        self._proje_data.stok.append(stok)
        self.logger.info(f"Stok eklendi: {stok.cinsi} ({stok.stok_boyu}mm, {stok.adet} adet)")

    def update_stock(self, index: int, stok: StokItem, *, strict: bool = True) -> None:
        """
        Mevcut stoku günceller.

        Args:
            index: Güncellenecek stoğun indeksi
            stok: Yeni stok verisi
            strict: True ise validation hataları exception fırlatır

        Raises:
            IndexError: Geçersiz index
            ValueError: Validation hatası (strict=True ise)
        """
        if self._proje_data is None:
            self.load()

        if index < 0 or index >= len(self._proje_data.stok):
            raise IndexError(f"Geçersiz stok index: {index}")

        # Validation
        errors = validate_stok(stok, strict=strict)
        if errors and strict:
            raise ValueError(f"Stok validation hatası: {'; '.join(errors)}")

        self._proje_data.stok[index] = stok
        self.logger.info(f"Stok güncellendi [#{index}]: {stok.cinsi}")

    def delete_stock(self, index: int) -> StokItem:
        """
        Stok siler.

        Args:
            index: Silinecek stoğun indeksi

        Returns:
            StokItem: Silinen stok

        Raises:
            IndexError: Geçersiz index
        """
        if self._proje_data is None:
            self.load()

        if index < 0 or index >= len(self._proje_data.stok):
            raise IndexError(f"Geçersiz stok index: {index}")

        silinen = self._proje_data.stok.pop(index)
        self.logger.info(f"Stok silindi [#{index}]: {silinen.cinsi}")
        return silinen

    def clear_all_stock(self) -> int:
        """
        Tüm stokları temizler.

        Returns:
            int: Silinen stok sayısı
        """
        if self._proje_data is None:
            self.load()

        sayı = len(self._proje_data.stok)
        self._proje_data.stok.clear()
        self.logger.info(f"Tüm stoklar temizlendi ({sayı} adet)")
        return sayı

    def find_stock(self, cinsi: str, stok_boyu: Optional[int] = None) -> List[StokItem]:
        """
        Belirli kriterlere göre stok arar.

        Args:
            cinsi: Profil cinsi (tam eşleşme)
            stok_boyu: Stok boyu (opsiyonel, None ise yoksayılır)

        Returns:
            List[StokItem]: Bulunan stoklar

        Example:
            >>> service = StockService(repo)
            >>> service.load()
            >>> ipe200_stoklar = service.find_stock("IPE200")
            >>> ipe200_6m = service.find_stock("IPE200", 6000)
        """
        if self._proje_data is None:
            self.load()

        sonuc = []
        for stok in self._proje_data.stok:
            if stok.cinsi == cinsi:
                if stok_boyu is None or stok.stok_boyu == stok_boyu:
                    sonuc.append(stok)

        return sonuc

    def get_total_stock_count(self) -> int:
        """
        Toplam stok çubuk sayısını döner.

        Returns:
            int: Toplam çubuk sayısı
        """
        if self._proje_data is None:
            self.load()

        return sum(stok.adet for stok in self._proje_data.stok)

    def save(self) -> None:
        """Değişiklikleri JSON dosyasına kaydeder."""
        if self._proje_data is None:
            return
        self.repository.save(self._proje_data)

    def sync(self) -> None:
        """Değişiklikleri hem JSON hem Excel'e kaydeder."""
        if self._proje_data is None:
            return
        self.repository.sync(self._proje_data)

    def import_from_excel(self, dosya_yolu: str) -> int:
        """
        Excel dosyasından stok verisini içe aktarır.

        Args:
            dosya_yolu: Excel dosya yolu

        Returns:
            int: İçe aktarılan stok sayısı

        Example:
            >>> service = StockService(repo)
            >>> service.load()
            >>> sayı = service.import_from_excel("stok.xlsx")
            >>> print(f"{sayı} stok yüklendi")
            >>> service.sync()
        """
        if self._proje_data is None:
            self.load()

        stok_listesi = self.repository._load_stok_from_excel(dosya_yolu)
        self._proje_data.stok = stok_listesi
        self.logger.info(f"Excel'den {len(stok_listesi)} stok yüklendi: {dosya_yolu}")
        return len(stok_listesi)

    def export_to_excel(self, dosya_yolu: Optional[str] = None) -> None:
        """
        Stok verisini Excel'e aktarır.

        Args:
            dosya_yolu: Hedef Excel dosya yolu (None = proje dizinindeki stok.xlsx)
        """
        if self._proje_data is None:
            self.load()

        if dosya_yolu is None:
            # Repository'nin default Excel yolunu kullan
            self.repository._save_stok_to_excel(self._proje_data.stok)
        else:
            # Geçici olarak Excel yolunu değiştir
            eski_yol = self.repository.excel_path
            self.repository.excel_path = dosya_yolu
            self.repository._save_stok_to_excel(self._proje_data.stok)
            self.repository.excel_path = eski_yol

        self.logger.info(f"Stok Excel'e aktarıldı: {dosya_yolu or 'stok.xlsx'}")
