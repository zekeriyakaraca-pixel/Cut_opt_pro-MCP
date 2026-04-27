"""
backend/reports/txt/operator_card.py — Metin Operatör Kartı
============================================================
Tek profil için operatöre yönelik çalışma kartı.
Sahada kullanım için baskı veya tablet gösterimi.

Çıktı örneği:
    ┌─────────────────────────────────────────┐
    │  OPERATÖR KARTI — IPE200                │
    │  Proje: Fabrika İnşaatı                 │
    └─────────────────────────────────────────┘

    Op.#1  ×3 çubuk
    ─────────────────────────────
    Kesim: 2500mm + 1800mm + 1550mm
    Fire: 150mm  (%97.5)
    Parçalar:
      • 2500mm → A1
      • 1800mm → A2
      • 1550mm → A3
"""

from backend.reports.base import BaseReport
from backend.algoritma import kesim_uzunluk, kesim_poz


class TxtOperatorCard(BaseReport):
    """
    Metin tabanlı operatör çalışma kartı üreticisi.

    Kullanım:
        card = TxtOperatorCard()
        metin = card.render("IPE200", sonuc_listesi, 6000, proje_bilgileri)
        card.save("operatör_karti.txt", metin)
    """

    LINE = "─" * 44

    def generate(self, profil: str, sonuc_listesi: list,
                 stok_boyu: int, proje_bilgileri: dict,
                 dosya_yolu: str = None) -> bool:
        """
        Operatör kartını üretir, dosya_yolu verilmişse kaydeder.

        Returns:
            True (başarılı) / False (hata)
        """
        try:
            metin = self.render(profil, sonuc_listesi, stok_boyu, proje_bilgileri)
            if dosya_yolu:
                self.save(dosya_yolu, metin)
            return True
        except Exception as e:
            self._log().error(f"TxtOperatorCard hatası: {e}")
            return False

    def render(self, profil: str, sonuc_listesi: list,
               stok_boyu: int, proje_bilgileri: dict) -> str:
        """
        Operatör kartını string olarak üretir.

        Args:
            profil:          Profil kodu (örn. "IPE200")
            sonuc_listesi:   [cubuk_dict, ...] — tek profil sonuçları
            stok_boyu:       Stok çubuğu uzunluğu (mm)
            proje_bilgileri: {"proje_ismi", "firma_ismi", ...}

        Returns:
            Kart metni
        """
        proje_ismi = proje_bilgileri.get("proje_ismi", "Proje")

        satirlar = []
        satirlar.append("┌" + "─" * 42 + "┐")
        satirlar.append(f"│  OPERATÖR KARTI — {profil:<22} │")
        satirlar.append(f"│  Proje: {proje_ismi:<33} │")
        satirlar.append(f"│  Stok Boyu: {stok_boyu} mm{' ' * 27}│")
        satirlar.append("└" + "─" * 42 + "┘")
        satirlar.append("")

        # Çubukları grupla
        gruplar = self._grupla(sonuc_listesi)

        for op_no, (adet, ornek) in enumerate(gruplar, 1):
            kesimler = ornek.get("kesimler", [])
            fire = ornek.get("fire", 0)
            verimlilik = ornek.get("verimlilik", 0)

            satirlar.append(f"Op.#{op_no}  ×{adet} çubuk")
            satirlar.append(self.LINE)

            kesim_str = " + ".join(f"{kesim_uzunluk(kesim)}mm" for kesim in kesimler)
            satirlar.append(f"  Kesim : {kesim_str}")
            satirlar.append(f"  Fire  : {fire}mm  (%{verimlilik})")
            satirlar.append("  Parçalar:")
            for kesim in kesimler:
                uzunluk = kesim_uzunluk(kesim)
                poz = kesim_poz(kesim)
                satirlar.append(f"    • {uzunluk}mm → {poz}")
            satirlar.append("")

        # Özet
        toplam = len(sonuc_listesi)
        ort_v = round(sum(cb["verimlilik"] for cb in sonuc_listesi) / toplam, 1) if toplam else 0
        satirlar.append(self.LINE)
        satirlar.append(f"  Toplam: {toplam} çubuk | Ort. Verimlilik: %{ort_v}")
        satirlar.append(self.LINE)

        return "\n".join(satirlar)

    def _grupla(self, sonuc_listesi: list) -> list:
        """Aynı kesim düzenine sahip çubukları gruplar."""
        grp = {}
        for cb in sonuc_listesi:
            anahtar = tuple(sorted(cb.get("kesimler", []), key=lambda x: -kesim_uzunluk(x)))
            grp.setdefault(anahtar, []).append(cb)

        return sorted(
            [(len(v), v[0]) for v in grp.values()],
            key=lambda x: -x[1]["verimlilik"]
        )

    def save(self, dosya_yolu: str, metin: str) -> None:
        """Kartı dosyaya kaydeder (UTF-8)."""
        with open(dosya_yolu, "w", encoding="utf-8") as f:
            f.write(metin)
        self._log().info(f"TxtOperatorCard kaydedildi: {dosya_yolu}")
