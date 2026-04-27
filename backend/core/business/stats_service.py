"""
backend/core/business/stats_service.py — İstatistik Hesaplama Servisi
=======================================================================
Qt-free business logic - Proje istatistiklerini hesaplar.

Dashboard için veri sağlar:
- Stok/Parça sayıları
- Verimlilik metrikleri
- Fire analizi
- Profil dağılımı
"""

from dataclasses import dataclass, field
from typing import Dict, Any
from backend.config import get_kg_m


@dataclass
class ProjeIstatistikleri:
    """Proje istatistik verileri"""
    toplam_stok_cubuk: int = 0
    toplam_parca: int = 0
    toplam_parca_adet: int = 0
    ortalama_verimlilik: float = 0.0
    toplam_fire_mm: int = 0
    profil_dagilimi: Dict[str, int] = field(default_factory=dict)  # top 10
    maliyet_toplam: float = 0.0
    fire_orani: float = 0.0
    kullanilan_cubuk: int = 0
    toplam_kg: float = 0.0


class StatsService:
    """İstatistik hesaplama servisi (Qt-free)"""

    def hesapla(self, data: dict, son_sonuclar: dict = None) -> ProjeIstatistikleri:
        """
        Proje verilerinden istatistikleri hesaplar.

        Args:
            data: Uygulama veri sözlüğü (stok, parcalar)
            son_sonuclar: Optimizasyon sonuçları (opsiyonel)

        Returns:
            ProjeIstatistikleri dataclass
        """
        stats = ProjeIstatistikleri()

        stok = data.get("stok", [])
        parcalar = data.get("parcalar", [])

        # Stok metrikleri
        stats.toplam_stok_cubuk = sum(s.get("adet", 0) for s in stok)

        # Parça metrikleri
        stats.toplam_parca = len(parcalar)
        stats.toplam_parca_adet = sum(p.get("adet", 0) for p in parcalar)

        # Profil dağılımı (top 10)
        stats.profil_dagilimi = self.profil_dagilimi_hesapla(stok)

        # Optimizasyon metrikleri (eğer varsa)
        if son_sonuclar:
            stats.ortalama_verimlilik = self._verimlilik_hesapla(son_sonuclar)
            stats.toplam_fire_mm = self._fire_hesapla(son_sonuclar)
            stats.kullanilan_cubuk = self._kullanilan_cubuk_hesapla(son_sonuclar)

            # Fire oranı (%)
            toplam_boy = stats.kullanilan_cubuk * 6000  # Varsayılan 6m
            if toplam_boy > 0:
                stats.fire_orani = (stats.toplam_fire_mm / toplam_boy) * 100

        # Maliyet hesaplama
        stats.maliyet_toplam = self._maliyet_hesapla(stok)

        # Toplam kg hesaplama
        stats.toplam_kg = self._kg_hesapla(stok)

        return stats

    def profil_dagilimi_hesapla(self, stok: list) -> dict:
        """
        Profil dağılımını hesaplar (top 10).

        Args:
            stok: Stok listesi

        Returns:
            {profil: adet} dict (en çok 10 profil)
        """
        from collections import Counter

        profil_adedi = Counter()

        for s in stok:
            profil = s.get("cinsi", "")
            adet = s.get("adet", 0)
            if profil:
                profil_adedi[profil] += adet

        # Top 10
        return dict(profil_adedi.most_common(10))

    def fire_trend_hesapla(self, sonuclar_gecmis: list) -> dict:
        """
        Geçmiş optimizasyonlardan fire trendini hesaplar.

        Args:
            sonuclar_gecmis: Geçmiş optimizasyon sonuçları listesi

        Returns:
            {tarih: fire_orani} dict
        """
        # Gelecekte implemente edilecek
        return {}

    def _verimlilik_hesapla(self, sonuclar: dict) -> float:
        """Ortalama verimlilik hesaplar (%0-100)."""
        verimlilikler = []

        for profil, cubuklar in sonuclar.items():
            for cubuk in cubuklar:
                if isinstance(cubuk, dict) and "verimlilik" in cubuk:
                    verimlilikler.append(cubuk["verimlilik"])

        if verimlilikler:
            return sum(verimlilikler) / len(verimlilikler)

        return 0.0

    def _fire_hesapla(self, sonuclar: dict) -> int:
        """Toplam fire miktarını hesaplar (mm)."""
        toplam_fire = 0

        for profil, cubuklar in sonuclar.items():
            for cubuk in cubuklar:
                if isinstance(cubuk, dict):
                    toplam_fire += cubuk.get("fire", 0)

        return toplam_fire

    def _kullanilan_cubuk_hesapla(self, sonuclar: dict) -> int:
        """Kullanılan toplam çubuk sayısını hesaplar."""
        toplam_cubuk = 0

        for profil, cubuklar in sonuclar.items():
            if isinstance(cubuklar, list):
                toplam_cubuk += len(cubuklar)

        return toplam_cubuk

    def _maliyet_hesapla(self, stok: list) -> float:
        """Toplam stok maliyetini hesaplar (₺)."""
        toplam_maliyet = 0.0

        for s in stok:
            stok_boyu = s.get("stok_boyu", 6000)  # mm
            adet = s.get("adet", 0)
            fiyat_m = s.get("fiyat_m", 0.0)

            # mm → m dönüşümü
            toplam_m = (stok_boyu / 1000.0) * adet
            toplam_maliyet += toplam_m * fiyat_m

        return toplam_maliyet

    def _kg_hesapla(self, stok: list) -> float:
        """Toplam stok kilogramını hesaplar (kg)."""
        toplam_kg = 0.0

        for s in stok:
            profil = s.get("cinsi", "")
            stok_boyu = s.get("stok_boyu", 6000)  # mm
            adet = s.get("adet", 0)

            kg_m = get_kg_m(profil)
            if kg_m > 0:
                toplam_m = (stok_boyu / 1000.0) * adet
                toplam_kg += toplam_m * kg_m

        return toplam_kg
