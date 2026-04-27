"""
Optimization Service

Kesim optimizasyonu iş mantığını içerir.

Sorumluluklar:
- Optimizasyon parametrelerini hazırlama
- Algoritma çağrısı
- Sonuçları formatlama
- Sonuç kaydetme

Kullanım:
    from backend.core.data.repository import DataRepository

    repo = DataRepository(proje_dir)
    service = OptimizationService(repo)

    # Optimizasyon çalıştır
    sonuclar = service.optimize()

    # Sonuçları kaydet
    service.save_results(sonuclar)
"""

import logging
from typing import Optional, Dict, List, Any

from backend.core.data.models import ProjeData, ParcaItem, KesimSonucu
from backend.core.data.repository import DataRepository
from backend.core.data.validators import validate_proje_data


class OptimizationService:
    """
    Optimizasyon servisi.

    Bu servis:
    - Repository'den veri okur
    - Optimizasyon algoritmasını çağırır
    - Sonuçları kaydeder
    - Raporlama verisi hazırlar

    Attributes:
        repository: Veri erişim katmanı
        _proje_data: Bellek içi proje verisi
    """

    def __init__(self, repository: DataRepository):
        """
        Optimization Service'i başlatır.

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
        Proje verisini yükler.

        Returns:
            ProjeData: Yüklenen proje verisi
        """
        self._proje_data = self.repository.load()
        return self._proje_data

    def optimize(
        self,
        *,
        fire_payi: Optional[int] = None,
        validate: bool = True
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Kesim optimizasyonu çalıştırır.

        Args:
            fire_payi: Testere payı (mm), None ise proje ayarlarından alınır
            validate: True ise veriler optimizasyon öncesi doğrulanır

        Returns:
            Dict[str, List[Dict]]: Profil bazlı optimizasyon sonuçları
                {
                    "IPE200": [
                        {
                            "cubuk_no": 1,
                            "kesimler": [(2500, "A1"), (2400, "A2")],
                            "fire": 97,
                            "stok_boyu": 6000,
                            "kullanilan": 5903,
                            "verimlilik": 98.4
                        },
                        ...
                    ],
                    ...
                }

        Raises:
            ValueError: Validation hatası (validate=True ise)
            RuntimeError: Optimizasyon algoritması hatası

        Example:
            >>> service = OptimizationService(repo)
            >>> service.load()
            >>> sonuclar = service.optimize()
            >>> print(f"Toplam profil: {len(sonuclar)}")
        """
        if self._proje_data is None:
            self.load()

        # Validation
        if validate:
            errors = validate_proje_data(self._proje_data)
            if errors:
                raise ValueError(f"Proje verisi geçersiz: {'; '.join(errors)}")

        # Fire payı
        if fire_payi is None:
            fire_payi = self._proje_data.ayarlar.fire_payi

        # Parçaları algoritma formatına çevir
        parcalar = [
            (p.uzunluk, p.adet, p.poz)
            for p in self._proje_data.parcalar
        ]

        if not parcalar:
            self.logger.warning("Hiç parça yok, optimizasyon atlandı")
            return {}

        # Stok boylarını profil bazlı dict'e çevir
        # (Her profil için stok_boyu tutuyoruz)
        stok_boylari: Dict[str, int] = {}
        for stok in self._proje_data.stok:
            if stok.cinsi not in stok_boylari:
                stok_boylari[stok.cinsi] = stok.stok_boyu

        # Algoritma çağrısı
        from backend.core.algorithms import optimize_kesim

        try:
            tum_sonuclar = optimize_kesim(parcalar, stok_boylari, fire_payi)
            self.logger.info(f"Optimizasyon tamamlandı: {len(tum_sonuclar)} profil")
            return tum_sonuclar
        except Exception as e:
            self.logger.error(f"Optimizasyon hatası: {e}")
            raise RuntimeError(f"Optimizasyon başarısız: {e}") from e

    def save_results(self, sonuclar: Dict[str, List[Dict[str, Any]]]) -> None:
        """
        Optimizasyon sonuçlarını proje verisine kaydeder.

        Args:
            sonuclar: optimize() fonksiyonundan dönen sonuçlar

        Note:
            Bu metod şu anda sadece log yapar. Gelecekte KesimSonucu
            modelini kullanarak sonuçları kalıcı olarak kaydedebilir.
        """
        if self._proje_data is None:
            self.load()

        toplam_cubuk = sum(len(cubuklar) for cubuklar in sonuclar.values())
        toplam_fire = sum(
            sum(c.get("fire", 0) for c in cubuklar)
            for cubuklar in sonuclar.values()
        )

        self.logger.info(
            f"Sonuçlar kaydedildi: {len(sonuclar)} profil, "
            f"{toplam_cubuk} çubuk, {toplam_fire}mm toplam fire"
        )

        # İleride: KesimSonucu modeline çevir ve repository'ye kaydet
        # kesim_sonuclari = [
        #     KesimSonucu(profil=profil, cubuklar=cubuklar, ...)
        #     for profil, cubuklar in sonuclar.items()
        # ]
        # self._proje_data.kesim_sonuclari = kesim_sonuclari
        # self.repository.save(self._proje_data)

    def get_part_list(self) -> List[ParcaItem]:
        """
        Parça listesini döner.

        Returns:
            List[ParcaItem]: Parça listesi
        """
        if self._proje_data is None:
            self.load()
        return self._proje_data.parcalar

    def add_part(self, parca: ParcaItem) -> None:
        """
        Yeni parça ekler.

        Args:
            parca: Eklenecek parça

        Example:
            >>> service = OptimizationService(repo)
            >>> service.load()
            >>> parca = ParcaItem(cinsi="IPE200", poz="A1", uzunluk=2500, adet=8)
            >>> service.add_part(parca)
            >>> service.save()
        """
        if self._proje_data is None:
            self.load()

        self._proje_data.parcalar.append(parca)
        self.logger.info(f"Parça eklendi: {parca.cinsi} {parca.poz} ({parca.uzunluk}mm)")

    def clear_all_parts(self) -> int:
        """
        Tüm parçaları temizler.

        Returns:
            int: Silinen parça sayısı
        """
        if self._proje_data is None:
            self.load()

        sayı = len(self._proje_data.parcalar)
        self._proje_data.parcalar.clear()
        self.logger.info(f"Tüm parçalar temizlendi ({sayı} adet)")
        return sayı

    def save(self) -> None:
        """Değişiklikleri JSON dosyasına kaydeder."""
        if self._proje_data is None:
            return
        self.repository.save(self._proje_data)

    def get_statistics(self) -> Dict[str, Any]:
        """
        Proje istatistiklerini döner.

        Returns:
            Dict: İstatistik bilgileri
                {
                    "toplam_stok_cinsi": int,
                    "toplam_cubuk": int,
                    "toplam_parca_tipi": int,
                    "toplam_parca_adet": int,
                    "profiller": List[str]
                }
        """
        if self._proje_data is None:
            self.load()

        # Benzersiz profiller
        profiller = set()
        for stok in self._proje_data.stok:
            profiller.add(stok.cinsi)
        for parca in self._proje_data.parcalar:
            profiller.add(parca.cinsi)

        return {
            "toplam_stok_cinsi": len(set(s.cinsi for s in self._proje_data.stok)),
            "toplam_cubuk": sum(s.adet for s in self._proje_data.stok),
            "toplam_parca_tipi": len(self._proje_data.parcalar),
            "toplam_parca_adet": sum(p.adet for p in self._proje_data.parcalar),
            "profiller": sorted(list(profiller)),
        }
