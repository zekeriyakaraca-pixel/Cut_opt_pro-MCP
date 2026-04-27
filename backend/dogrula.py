"""
dogrula.py — Veri doğrulama katmanı
=====================================
Stok ve parça kayıtlarını kaydetmeden önce doğrular.
Hataları liste olarak döner; boş liste = geçerli.

Kullanım:
    from backend.dogrula import stok_dogrula, parca_dogrula, uyumsuzluk_kontrol

    hatalar = stok_dogrula(kayit)
    if hatalar:
        messagebox.showerror("Doğrulama Hatası", "\n".join(hatalar))
        return

    uyarilар = uyumsuzluk_kontrol(parcalar, stok)
    # dict: {"eksik_profil": [...], "eksik_kalite": [...], "uyumlu": [...]}
"""

import re
from backend.config import PROFIL_STANDARTLARI, normalize_kod, _PROFIL_DB_NORM

# OR-3: Geçersiz karakter regex — script injection / path traversal karakterleri
_GECERSIZ_KAR = re.compile(r'[<>"\'/\\;|&$`\x00-\x1f]')

# ── Geçerli çelik kaliteleri (büyük harf normalleştirilmiş)
GECERLI_KALITELER = {
    "S235JR", "S235J0", "S235J2",
    "S275JR", "S275J0", "S275J2",
    "S355JR", "S355J0", "S355J2", "S355K2",
    "S420ML", "S460ML",
    "St37", "St44", "St52",          # eski Alman normları (sahada hâlâ kullanılıyor)
}

STOK_BOYU_MIN  = 100      # mm
STOK_BOYU_MAX  = 24_000   # mm — 24 metre
ADET_MAX       = 9_999


# ─────────────────────────────────────────────
#  STOK DOĞRULAMA
# ─────────────────────────────────────────────
def stok_dogrula(kayit: dict, mevcut_stok: list = None) -> list[str]:
    """
    Tek bir stok kaydını doğrular.
    kayit: {"cinsi", "stok_boyu", "adet", "kalite", ...}
    Döner: hata mesajları listesi (boş = geçerli)
    """
    hatalar = []

    # 1. Profil cinsi
    cinsi = str(kayit.get("cinsi", "")).strip()
    if not cinsi:
        hatalar.append("Profil cinsi boş olamaz.")
    elif cinsi.startswith("───"):
        hatalar.append("Geçersiz profil cinsi seçildi.")
    elif _GECERSIZ_KAR.search(cinsi):
        hatalar.append(f"Profil cinsi geçersiz karakter içeriyor: '{cinsi}'")
    elif cinsi != "Diğer" and normalize_kod(cinsi) not in _PROFIL_DB_NORM:
        # Veritabanında yoksa uyarı ver ama engelleme (özel profil girilmiş olabilir)
        hatalar.append(f"⚠  '{cinsi}' profil veritabanında bulunamadı. Yine de kaydedilecek.")

    # 2. Stok boyu
    try:
        sb = int(float(str(kayit.get("stok_boyu", 0))))
        if sb < STOK_BOYU_MIN:
            hatalar.append(f"Stok boyu en az {STOK_BOYU_MIN} mm olmalıdır (girilen: {sb} mm).")
        elif sb > STOK_BOYU_MAX:
            hatalar.append(f"Stok boyu en fazla {STOK_BOYU_MAX} mm olabilir (girilen: {sb} mm).")
    except (ValueError, TypeError):
        hatalar.append("Stok boyu geçerli bir sayı olmalıdır.")

    # 3. Adet
    try:
        adet = int(float(str(kayit.get("adet", 0))))
        if adet <= 0:
            hatalar.append("Adet en az 1 olmalıdır.")
        elif adet > ADET_MAX:
            hatalar.append(f"Adet {ADET_MAX}'dan büyük olamaz (girilen: {adet}).")
    except (ValueError, TypeError):
        hatalar.append("Adet geçerli bir tam sayı olmalıdır.")

    # 4. Kalite
    kalite = str(kayit.get("kalite", "")).strip()
    if not kalite:
        hatalar.append("Kalite boş olamaz (örn: S235JR).")
    elif kalite.upper() not in {k.upper() for k in GECERLI_KALITELER}:
        # Uyarı — hata değil, bilinmeyen kalite olabilir (özel sipariş vb.)
        hatalar.append(
            f"⚠ '{kalite}' bilinen bir çelik kalitesi değil. "
            f"Devam etmek istiyorsanız tekrar kaydedin. "
            f"Bilinen kaliteler: {', '.join(sorted(GECERLI_KALITELER))}"
        )

    return hatalar


# ─────────────────────────────────────────────
#  PARÇA DOĞRULAMA
# ─────────────────────────────────────────────
def parca_dogrula(kayit: dict, mevcut_parcalar: list = None,
                  stok_boylari: dict = None) -> list[str]:
    """
    Tek bir parça kaydını doğrular.
    kayit: {"poz", "cinsi", "uzunluk", "adet", "kalite"}
    mevcut_parcalar: tekrarlayan poz kontrolü için
    stok_boylari: {cinsi: max_stok_boyu} — parça boyunun stoktan büyük olup olmadığını kontrol
    Döner: hata mesajları listesi (boş = geçerli)
    """
    hatalar = []

    # 1. Poz numarası
    poz = str(kayit.get("poz", "")).strip()
    if not poz:
        hatalar.append("Poz numarası boş olamaz.")
    elif _GECERSIZ_KAR.search(poz):
        hatalar.append(f"Poz numarası geçersiz karakter içeriyor: '{poz}'")
    elif mevcut_parcalar is not None:
        # Aynı poz numarası + cinsi kombinasyonu zaten var mı?
        tekrar = [p for p in mevcut_parcalar
                  if str(p.get("poz", "")).strip() == poz
                  and str(p.get("cinsi", "")).strip() == str(kayit.get("cinsi", "")).strip()]
        if tekrar:
            hatalar.append(
                f"'{poz}' poz numarası bu profil için zaten mevcut. "
                f"Farklı bir poz numarası kullanın veya mevcut kaydı düzenleyin."
            )

    # 2. Profil cinsi
    cinsi = str(kayit.get("cinsi", "")).strip()
    if not cinsi:
        hatalar.append("Profil cinsi boş olamaz.")
    elif cinsi.upper().startswith("PL"):
        hatalar.append(f"'{cinsi}' bir plaka kaydıdır. Bu program sadece profil kesim optimizasyonu yapar.")
    elif cinsi.startswith("───"):
        hatalar.append("Geçersiz profil cinsi seçildi.")
    elif _GECERSIZ_KAR.search(cinsi):
        hatalar.append(f"Profil cinsi geçersiz karakter içeriyor: '{cinsi}'")
    elif cinsi != "Diğer" and normalize_kod(cinsi) not in _PROFIL_DB_NORM:
        # Uyarı — engelleme
        hatalar.append(f"⚠  '{cinsi}' profil veritabanında bulunamadı. Ağırlık değeri hesaplanamayacak.")

    # 3. Uzunluk
    try:
        uzunluk = int(float(str(kayit.get("uzunluk", 0))))
        if uzunluk <= 0:
            hatalar.append("Uzunluk 0'dan büyük olmalıdır.")
        elif uzunluk > STOK_BOYU_MAX:
            hatalar.append(
                f"Uzunluk {STOK_BOYU_MAX} mm'den büyük olamaz (girilen: {uzunluk} mm)."
            )
        elif stok_boylari and cinsi in stok_boylari:
            max_sb = stok_boylari[cinsi]
            if uzunluk > max_sb:
                hatalar.append(
                    f"⚠ Parça boyu ({uzunluk} mm), bu profil için stok boyundan "
                    f"({max_sb} mm) büyük — yerleştirilemez."
                )
    except (ValueError, TypeError):
        hatalar.append("Uzunluk geçerli bir sayı olmalıdır.")

    # 4. Adet
    try:
        adet = int(float(str(kayit.get("adet", 0))))
        if adet <= 0:
            hatalar.append("Adet en az 1 olmalıdır.")
        elif adet > ADET_MAX:
            hatalar.append(f"Adet {ADET_MAX}'dan büyük olamaz.")
    except (ValueError, TypeError):
        hatalar.append("Adet geçerli bir tam sayı olmalıdır.")

    # 5. Kalite
    kalite = str(kayit.get("kalite", "")).strip()
    if not kalite:
        hatalar.append("Kalite boş olamaz (örn: S235JR).")
    elif kalite.upper() not in {k.upper() for k in GECERLI_KALITELER}:
        hatalar.append(
            f"⚠ '{kalite}' bilinen bir çelik kalitesi değil. "
            f"Devam etmek istiyorsanız tekrar kaydedin."
        )

    return hatalar


# ─────────────────────────────────────────────
#  STOK–PARÇA UYUMSUZLUK KONTROLÜ
# ─────────────────────────────────────────────
def uyumsuzluk_kontrol(parcalar: list, stok: list) -> dict:
    """
    Parça listesi ile stok arasındaki uyumsuzlukları tespit eder.
    Döner: {"eksik_profil", "eksik_kalite", "uyumlu", "tamam"}
    """
    bos = {"eksik_profil": [], "eksik_kalite": [], "uyumlu": [], "tamam": True}
    try:
        eksik_profil = []
        eksik_kalite = []
        uyumlu       = []

        stok_indeks   = {}
        stok_kaliteler = {}
        for s in stok:
            cinsi = s.get("cinsi", "")
            if not cinsi:
                continue
            kal = s.get("kalite", "S235JR")
            stok_indeks[(cinsi, kal)] = stok_indeks.get((cinsi, kal), 0) + s.get("adet", 0)
            stok_kaliteler.setdefault(cinsi, set()).add(kal)

        parca_kombinasyonlar = set()
        for p in parcalar:
            cinsi = p.get("cinsi", "")
            if cinsi:
                parca_kombinasyonlar.add((cinsi, p.get("kalite", "S235JR")))

        for (profil, kalite) in sorted(parca_kombinasyonlar):
            if profil not in stok_kaliteler:
                eksik_profil.append((profil, kalite))
            elif kalite not in stok_kaliteler[profil]:
                mevcut = sorted(stok_kaliteler[profil])
                eksik_kalite.append((profil, kalite, mevcut))
            else:
                uyumlu.append((profil, kalite))

        return {
            "eksik_profil": eksik_profil,
            "eksik_kalite": eksik_kalite,
            "uyumlu":       uyumlu,
            "tamam":        not eksik_profil and not eksik_kalite,
        }
    except Exception as e:
        from backend.log import log
        log.error(f"uyumsuzluk_kontrol hatası: {e}")
        return bos
