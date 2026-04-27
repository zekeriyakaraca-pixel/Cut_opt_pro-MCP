"""
backend/reports/txt/material_report.py — Metin Malzeme Raporu
==============================================================
Malzeme ihtiyaç listesini düz metin olarak üretir.
Satın alma departmanı için e-posta veya yazdırma kullanımı.

Çıktı örneği:
    MALZEME İHTİYAÇ LİSTESİ — Proje 1
    ══════════════════════════════════

    Profil        Stok(mm)  Adet  Toplam(m)  Ağırlık(kg)
    ──────────────────────────────────────────────────────
    IPE200        6000       3     18.0       154.8
    IPE160        6000       2     12.0        84.0
    ──────────────────────────────────────────────────────
    TOPLAM                   5     30.0       238.8 kg
"""

from backend.reports.base import BaseReport


class TxtMaterialReport(BaseReport):
    """
    Metin tabanlı malzeme listesi üreticisi.

    Kullanım:
        rpr = TxtMaterialReport()
        metin = rpr.render(tum_sonuclar, stok_boylari, stok_data, proje_bilgileri)
        rpr.save("malzeme.txt", metin)
    """

    LINE = "─" * 62

    def generate(self, tum_sonuclar: dict, stok_boylari: dict,
                 stok_data: list, proje_bilgileri: dict,
                 dosya_yolu: str = None) -> bool:
        """
        Malzeme raporunu üretir, dosya_yolu verilmişse kaydeder.

        Returns:
            True (başarılı) / False (hata)
        """
        try:
            metin = self.render(tum_sonuclar, stok_boylari, stok_data, proje_bilgileri)
            if dosya_yolu:
                self.save(dosya_yolu, metin)
            return True
        except Exception as e:
            self._log().error(f"TxtMaterialReport hatası: {e}")
            return False

    def render(self, tum_sonuclar: dict, stok_boylari: dict,
               stok_data: list, proje_bilgileri: dict) -> str:
        """
        Malzeme listesini string olarak üretir.

        Args:
            tum_sonuclar:    {profil: [cubuk_dict, ...], ...}
            stok_boylari:    {profil: stok_boyu_mm, ...}
            stok_data:       [{"cinsi", "adet", "fiyat", ...}, ...]
            proje_bilgileri: {"proje_ismi", "firma_ismi", ...}

        Returns:
            Rapor metni
        """
        from datetime import datetime
        from backend.config import get_kg_m

        proje_ismi = proje_bilgileri.get("proje_ismi", "Proje")
        firma_ismi = proje_bilgileri.get("firma_ismi", "")
        tarih = datetime.now().strftime("%d.%m.%Y %H:%M")

        satirlar = []
        satirlar.append(f"MALZEME İHTİYAÇ LİSTESİ — {proje_ismi}")
        if firma_ismi:
            satirlar.append(f"Firma: {firma_ismi}")
        satirlar.append(f"Tarih: {tarih}")
        satirlar.append("═" * 62)
        satirlar.append("")

        # Tablo başlıkları
        satirlar.append(
            f"{'Profil':<14} {'Stok(mm)':>8}  {'Adet':>4}  "
            f"{'Top.(m)':>9}  {'Ağırlık(kg)':>11}  {'Sipariş':>7}"
        )
        satirlar.append(self.LINE)

        toplam_adet = 0
        toplam_m = 0.0
        toplam_kg = 0.0

        for profil, sonuc_listesi in tum_sonuclar.items():
            stok_boyu = stok_boylari.get(profil, 6000)
            adet = len(sonuc_listesi)
            toplam_m_profil = round((stok_boyu * adet) / 1000, 2)

            kg_m = get_kg_m(profil)
            kg = round(toplam_m_profil * kg_m, 2) if kg_m > 0 else 0.0

            # Stok durumu
            stokta = sum(
                s["adet"] for s in stok_data
                if s.get("cinsi") == profil
            )
            siparis = max(0, adet - stokta)

            siparis_str = f"SİPARİŞ: {siparis}" if siparis > 0 else "STOKTA ✓"

            satirlar.append(
                f"{profil:<14} {stok_boyu:>8}  {adet:>4}  "
                f"{toplam_m_profil:>9.2f}  {kg:>11.2f}  {siparis_str:>7}"
            )

            toplam_adet += adet
            toplam_m += toplam_m_profil
            toplam_kg += kg

        # Toplam satırı
        satirlar.append(self.LINE)
        satirlar.append(
            f"{'TOPLAM':<14} {' ':>8}  {toplam_adet:>4}  "
            f"{toplam_m:>9.2f}  {toplam_kg:>11.2f} kg"
        )
        satirlar.append("")

        return "\n".join(satirlar)

    def save(self, dosya_yolu: str, metin: str) -> None:
        """Raporu dosyaya kaydeder (UTF-8)."""
        with open(dosya_yolu, "w", encoding="utf-8") as f:
            f.write(metin)
        self._log().info(f"TxtMaterialReport kaydedildi: {dosya_yolu}")
