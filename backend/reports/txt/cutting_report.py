"""
backend/reports/txt/cutting_report.py — Metin Kesim Raporu
===========================================================
Tüm profiller için kesim planı özetini düz metin olarak üretir.
PDF/Excel gerektirmez — konsol/log çıktısı veya .txt dosyası için.

Çıktı örneği:
    ╔══════════════════════════════════════╗
    ║     KESIM RAPORU — Proje 1           ║
    ╚══════════════════════════════════════╝

    [ IPE200 ] — 3 çubuk, Ort. Verimlilik: %94.2
    ─────────────────────────────────────────────
    Çubuk #1 | Kullanılan: 5850mm | Fire: 150mm | %97.5
      • 2500mm (Poz: A1)
      • 1800mm (Poz: A2)
      • 1550mm (Poz: A3)
    ...
"""

from backend.reports.base import BaseReport
from backend.algoritma import kesim_uzunluk, kesim_poz


class TxtCuttingReport(BaseReport):
    """
    Metin tabanlı kesim raporu üreticisi.

    Kullanım:
        rpr = TxtCuttingReport()
        metin = rpr.render(tum_sonuclar, stok_boylari, fire_payi, proje_bilgileri)
        rpr.save("rapor.txt", metin)
    """

    LINE = "─" * 56

    def generate(self, tum_sonuclar: dict, stok_boylari: dict,
                 fire_payi: int, proje_bilgileri: dict,
                 dosya_yolu: str = None) -> bool:
        """
        Kesim raporunu üretir, dosya_yolu verilmişse kaydeder.

        Returns:
            True (başarılı) / False (hata)
        """
        try:
            metin = self.render(tum_sonuclar, stok_boylari, fire_payi, proje_bilgileri)
            if dosya_yolu:
                self.save(dosya_yolu, metin)
            return True
        except Exception as e:
            self._log().error(f"TxtCuttingReport hatası: {e}")
            return False

    def render(self, tum_sonuclar: dict, stok_boylari: dict,
               fire_payi: int, proje_bilgileri: dict) -> str:
        """
        Kesim raporunu string olarak üretir.

        Args:
            tum_sonuclar:    {profil: [cubuk_dict, ...], ...}
            stok_boylari:    {profil: stok_boyu_mm, ...}
            fire_payi:       Testere fire payı (mm)
            proje_bilgileri: {"proje_ismi", "firma_ismi", ...}

        Returns:
            Rapor metni
        """
        from datetime import datetime
        proje_ismi = proje_bilgileri.get("proje_ismi", "Proje")
        firma_ismi = proje_bilgileri.get("firma_ismi", "")
        tarih = datetime.now().strftime("%d.%m.%Y %H:%M")

        satirlar = []
        satirlar.append("╔" + "═" * 54 + "╗")
        satirlar.append(f"║  KESIM RAPORU — {proje_ismi:<37}║")
        if firma_ismi:
            satirlar.append(f"║  Firma: {firma_ismi:<45}║")
        satirlar.append(f"║  Tarih: {tarih:<45}║")
        satirlar.append(f"║  Fire Payı: {fire_payi} mm{' ' * 41}║")
        satirlar.append("╚" + "═" * 54 + "╝")
        satirlar.append("")

        toplam_cubuk = 0
        toplam_fire_mm = 0

        for profil, sonuc_listesi in tum_sonuclar.items():
            stok_boyu = stok_boylari.get(profil, 6000)
            adet = len(sonuc_listesi)
            toplam_cubuk += adet

            ort_verimlilik = round(
                sum(cb["verimlilik"] for cb in sonuc_listesi) / adet, 1
            ) if adet else 0

            profil_fire = sum(cb["fire"] for cb in sonuc_listesi)
            toplam_fire_mm += profil_fire

            satirlar.append(
                f"[ {profil} ] — {adet} çubuk | "
                f"Stok: {stok_boyu}mm | "
                f"Ort. Verimlilik: %{ort_verimlilik}"
            )
            satirlar.append(self.LINE)

            for i, cb in enumerate(sonuc_listesi, 1):
                verimlilik = cb.get("verimlilik", 0)
                kullanilan = cb.get("kullanilan", 0)
                fire = cb.get("fire", 0)
                satirlar.append(
                    f"  Çubuk #{i:>2} | "
                    f"Kullanılan: {kullanilan}mm | "
                    f"Fire: {fire}mm | "
                    f"%{verimlilik}"
                )
                for kesim in cb.get("kesimler", []):
                    uzunluk = kesim_uzunluk(kesim)
                    poz = kesim_poz(kesim)
                    satirlar.append(f"    • {uzunluk}mm  (Poz: {poz})")

            satirlar.append("")

        # Genel özet
        satirlar.append("═" * 56)
        satirlar.append(f"  GENEL ÖZET")
        satirlar.append(f"  Toplam profil tipi : {len(tum_sonuclar)}")
        satirlar.append(f"  Toplam çubuk       : {toplam_cubuk}")
        satirlar.append(f"  Toplam fire        : {toplam_fire_mm} mm")
        satirlar.append("═" * 56)

        return "\n".join(satirlar)

    def save(self, dosya_yolu: str, metin: str) -> None:
        """Raporu dosyaya kaydeder (UTF-8)."""
        with open(dosya_yolu, "w", encoding="utf-8") as f:
            f.write(metin)
        self._log().info(f"TxtCuttingReport kaydedildi: {dosya_yolu}")
