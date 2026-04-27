"""
backend/core/business/cost_service.py — Maliyet Hesaplama Servisi
===================================================================
Qt-free business logic - Maliyet analizi ve hesaplama.

Özellikler:
- Stok maliyeti
- Fire maliyeti
- Kâr marjı hesaplama
- Profil bazlı maliyet dağılımı
"""

from dataclasses import dataclass
from typing import List, Dict
from backend.config import get_kg_m


@dataclass
class MaliyetSonucu:
    """Tek bir profil için maliyet sonucu"""
    profil: str
    kg_m: float  # kg/m
    fiyat_m: float  # ₺/m
    toplam_m: float  # metre
    toplam_kg: float  # kg
    toplam_maliyet: float  # ₺
    fire_m: float = 0.0  # fire metre
    fire_maliyet: float = 0.0  # fire maliyeti (₺)


class CostService:
    """Maliyet hesaplama servisi (Qt-free)"""

    def hesapla_stok_maliyet(self, stok: list) -> List[MaliyetSonucu]:
        """
        Stok listesindeki her profil için maliyet hesaplar.

        Args:
            stok: Stok veri listesi

        Returns:
            MaliyetSonucu listesi (profil bazlı)
        """
        sonuclar = []
        profil_grubu: Dict[str, list] = {}

        # Profilleri grupla
        for s in stok:
            profil = s.get("cinsi", "")
            if profil:
                if profil not in profil_grubu:
                    profil_grubu[profil] = []
                profil_grubu[profil].append(s)

        # Her profil için maliyet hesapla
        for profil, stoklar in profil_grubu.items():
            kg_m = get_kg_m(profil)
            toplam_m = 0.0
            ortalama_fiyat = 0.0
            fiyat_sayisi = 0

            for s in stoklar:
                stok_boyu = s.get("stok_boyu", 6000)  # mm
                adet = s.get("adet", 0)
                fiyat_m = s.get("fiyat_m", 0.0)

                # mm → m
                toplam_m += (stok_boyu / 1000.0) * adet

                # Ortalama fiyat hesapla
                if fiyat_m > 0:
                    ortalama_fiyat += fiyat_m
                    fiyat_sayisi += 1

            if fiyat_sayisi > 0:
                ortalama_fiyat /= fiyat_sayisi

            toplam_kg = toplam_m * kg_m
            toplam_maliyet = toplam_m * ortalama_fiyat

            sonuc = MaliyetSonucu(
                profil=profil,
                kg_m=kg_m,
                fiyat_m=ortalama_fiyat,
                toplam_m=toplam_m,
                toplam_kg=toplam_kg,
                toplam_maliyet=toplam_maliyet
            )

            sonuclar.append(sonuc)

        return sonuclar

    def hesapla_fire_maliyet(self, sonuclar: dict, stok: list) -> float:
        """
        Optimizasyon sonuçlarından fire maliyetini hesaplar.

        Args:
            sonuclar: Optimizasyon sonuçları {profil: [cubuk_listesi]}
            stok: Stok verileri (fiyat bilgisi için)

        Returns:
            Toplam fire maliyeti (₺)
        """
        toplam_fire_maliyet = 0.0

        # Profil → fiyat mapping
        profil_fiyat = {}
        for s in stok:
            profil = s.get("cinsi", "")
            fiyat_m = s.get("fiyat_m", 0.0)
            if profil and fiyat_m > 0:
                profil_fiyat[profil] = fiyat_m

        # Her profil için fire maliyeti
        for profil, cubuklar in sonuclar.items():
            if profil not in profil_fiyat:
                continue

            fiyat_m = profil_fiyat[profil]

            for cubuk in cubuklar:
                if isinstance(cubuk, dict):
                    fire_mm = cubuk.get("fire", 0)
                    fire_m = fire_mm / 1000.0
                    toplam_fire_maliyet += fire_m * fiyat_m

        return toplam_fire_maliyet

    def kar_marji_hesapla(self, maliyet: float, satis_fiyat: float) -> float:
        """
        Kâr marjını hesaplar.

        Args:
            maliyet: Toplam maliyet (₺)
            satis_fiyat: Satış fiyatı (₺)

        Returns:
            Kâr marjı (% 0-100)
        """
        if satis_fiyat <= 0:
            return 0.0

        kar = satis_fiyat - maliyet
        marj = (kar / satis_fiyat) * 100

        return max(0.0, marj)

    def profil_bazli_maliyet(self, stok: list, sonuclar: dict = None) -> Dict[str, dict]:
        """
        Her profil için detaylı maliyet bilgisi.

        Args:
            stok: Stok verileri
            sonuclar: Optimizasyon sonuçları (opsiyonel, fire için)

        Returns:
            {profil: {maliyet, fire_maliyet, toplam}} dict
        """
        maliyet_sonuclari = self.hesapla_stok_maliyet(stok)
        profil_maliyet = {}

        for sonuc in maliyet_sonuclari:
            profil_maliyet[sonuc.profil] = {
                "stok_maliyet": sonuc.toplam_maliyet,
                "kg": sonuc.toplam_kg,
                "metre": sonuc.toplam_m,
                "fiyat_m": sonuc.fiyat_m,
                "fire_maliyet": 0.0,
                "toplam_maliyet": sonuc.toplam_maliyet
            }

        # Fire maliyetlerini ekle (eğer sonuçlar varsa)
        if sonuclar:
            profil_fiyat = {}
            for s in stok:
                profil = s.get("cinsi", "")
                fiyat_m = s.get("fiyat_m", 0.0)
                if profil and fiyat_m > 0:
                    profil_fiyat[profil] = fiyat_m

            for profil, cubuklar in sonuclar.items():
                if profil not in profil_maliyet or profil not in profil_fiyat:
                    continue

                fiyat_m = profil_fiyat[profil]
                fire_maliyet = 0.0

                for cubuk in cubuklar:
                    if isinstance(cubuk, dict):
                        fire_mm = cubuk.get("fire", 0)
                        fire_m = fire_mm / 1000.0
                        fire_maliyet += fire_m * fiyat_m

                profil_maliyet[profil]["fire_maliyet"] = fire_maliyet
                profil_maliyet[profil]["toplam_maliyet"] += fire_maliyet

        return profil_maliyet
