"""
Veri Doğrulama Modülü - CutOpt Pro
===================================

Stok ve parça kayıtlarını kaydetmeden önce doğrular.
Dataclass modelleri ile entegre çalışır.

Kullanım:
    from backend.core.data.validators import validate_stok, validate_parca
    from backend.core.data.models import StokItem

    stok = StokItem(cinsi="IPE200", stok_boyu=6000, adet=10)
    errors = validate_stok(stok)

    if errors:
        print("Hatalar:", errors)
    else:
        print("Geçerli!")

Not:
    - Dataclass'ların __post_init__ metodları temel validasyonu yapar
    - Bu modül iş mantığı seviyesinde doğrulama yapar
    - Örnek: stok-parça uyumluluğu, profil standartları kontrolü
"""

from typing import List, Dict, Any, Tuple, Set
from backend.core.data.models import StokItem, ParcaItem, ProjeData

# ─────────────────────────────────────────────────
#  SABITLER
# ─────────────────────────────────────────────────

# Geçerli çelik kaliteleri (büyük harf normalleştirilmiş)
VALID_KALITELER = {
    "S235JR", "S235J0", "S235J2",
    "S275JR", "S275J0", "S275J2",
    "S355JR", "S355J0", "S355J2", "S355K2",
    "S420ML", "S460ML",
    "St37", "St44", "St52",  # Eski Alman normları (hâlâ kullanılıyor)
}

STOK_BOYU_MIN = 100      # mm
STOK_BOYU_MAX = 24_000   # mm — 24 metre
ADET_MAX = 9_999


# ─────────────────────────────────────────────────
#  STOK DOĞRULAMA
# ─────────────────────────────────────────────────

def validate_stok(stok: StokItem, *, strict: bool = False) -> List[str]:
    """
    Stok kaydını iş mantığı seviyesinde doğrular.

    Args:
        stok: Doğrulanacak stok item
        strict: True ise uyarıları da hata olarak döner

    Returns:
        Hata/uyarı mesajları listesi (boşsa geçerli)

    Examples:
        >>> from backend.core.data.models import StokItem
        >>> stok = StokItem(cinsi="IPE200", stok_boyu=6000, adet=10)
        >>> errors = validate_stok(stok)
        >>> len(errors)
        0
    """
    errors = []

    # 1. Profil cinsi kontrolü
    if not stok.cinsi or not stok.cinsi.strip():
        errors.append("Profil cinsi boş olamaz")
        return errors  # Diğer kontrollere gerek yok

    if stok.cinsi.startswith("───"):
        errors.append("Geçersiz profil cinsi seçildi (ayraç seçilmiş)")

    # 2. Stok boyu aralık kontrolü
    if stok.stok_boyu < STOK_BOYU_MIN:
        errors.append(
            f"Stok boyu en az {STOK_BOYU_MIN} mm olmalı (girilen: {stok.stok_boyu} mm)"
        )
    elif stok.stok_boyu > STOK_BOYU_MAX:
        errors.append(
            f"Stok boyu en fazla {STOK_BOYU_MAX} mm olabilir (girilen: {stok.stok_boyu} mm)"
        )

    # 3. Adet üst sınır kontrolü (alt sınır dataclass'ta)
    if stok.adet > ADET_MAX:
        errors.append(f"Adet {ADET_MAX}'dan büyük olamaz (girilen: {stok.adet})")

    # 4. Kalite kontrolü (uyarı seviyesi)
    if stok.kalite.upper() not in {k.upper() for k in VALID_KALITELER}:
        warning = (
            f"⚠ '{stok.kalite}' bilinen bir çelik kalitesi değil. "
            f"Özel sipariş ise devam edebilirsiniz.\n"
            f"Bilinen kaliteler: {', '.join(sorted(VALID_KALITELER))}"
        )
        if strict:
            errors.append(warning)
        else:
            # Soft warning - hata olarak dönmüyoruz ama loglayabiliriz
            pass

    # 5. Fiyat mantık kontrolü (opsiyonel)
    if stok.fiyat_m > 10000:  # TL/m - makul üst sınır
        errors.append(
            f"⚠ Fiyat çok yüksek görünüyor: {stok.fiyat_m} TL/m. "
            f"Lütfen kontrol edin."
        )

    return errors


def validate_stok_dict(stok_data: Dict[str, Any], *, strict: bool = False) -> List[str]:
    """
    Dict formatındaki stok verisini doğrular (eski API uyumluluğu için).

    Args:
        stok_data: {"cinsi": str, "stok_boyu": int, "adet": int, ...}
        strict: Sıkı doğrulama modu

    Returns:
        Hata mesajları listesi
    """
    try:
        stok = StokItem(**stok_data)
        return validate_stok(stok, strict=strict)
    except (ValueError, TypeError) as e:
        return [f"Stok verisi geçersiz: {e}"]


# ─────────────────────────────────────────────────
#  PARÇA DOĞRULAMA
# ─────────────────────────────────────────────────

def validate_parca(
    parca: ParcaItem,
    *,
    mevcut_parcalar: List[ParcaItem] = None,
    stok_boylari: Dict[str, int] = None,
    strict: bool = False
) -> List[str]:
    """
    Parça kaydını iş mantığı seviyesinde doğrular.

    Args:
        parca: Doğrulanacak parça item
        mevcut_parcalar: Tekrarlayan poz kontrolü için (opsiyonel)
        stok_boylari: {profil_cinsi: max_stok_boyu} mapping (opsiyonel)
        strict: Uyarıları da hata olarak döner

    Returns:
        Hata/uyarı mesajları listesi

    Examples:
        >>> from backend.core.data.models import ParcaItem
        >>> parca = ParcaItem(cinsi="IPE200", poz="A1", uzunluk=2500, adet=8)
        >>> errors = validate_parca(parca)
        >>> len(errors)
        0
    """
    errors = []

    # 1. Poz numarası boşluk kontrolü
    if not parca.poz or not parca.poz.strip():
        errors.append("Poz numarası boş olamaz")
        return errors

    if parca.poz.startswith("───"):
        errors.append("Geçersiz poz numarası (ayraç seçilmiş)")

    # 2. Poz tekrar kontrolü
    if mevcut_parcalar:
        tekrar = [
            p for p in mevcut_parcalar
            if p.poz.strip().upper() == parca.poz.strip().upper()
            and p.cinsi.strip().upper() == parca.cinsi.strip().upper()
        ]
        if tekrar:
            errors.append(
                f"'{parca.poz}' poz numarası '{parca.cinsi}' profili için zaten mevcut. "
                f"Farklı poz kullanın veya mevcut kaydı düzenleyin."
            )

    # 3. Profil cinsi kontrolü
    if not parca.cinsi or not parca.cinsi.strip():
        errors.append("Profil cinsi boş olamaz")
        return errors

    if parca.cinsi.startswith("───"):
        errors.append("Geçersiz profil cinsi seçildi")

    # 4. Uzunluk aralık kontrolü
    if parca.uzunluk > STOK_BOYU_MAX:
        errors.append(
            f"Uzunluk {STOK_BOYU_MAX} mm'den büyük olamaz (girilen: {parca.uzunluk} mm)"
        )

    # 5. Uzunluk-stok uyumluluğu
    if stok_boylari and parca.cinsi in stok_boylari:
        max_stok_boyu = stok_boylari[parca.cinsi]
        if parca.uzunluk > max_stok_boyu:
            errors.append(
                f"⚠ Parça uzunluğu ({parca.uzunluk} mm), "
                f"'{parca.cinsi}' profilinin stok boyundan ({max_stok_boyu} mm) büyük. "
                f"Optimizasyonda yerleştirilemez."
            )

    # 6. Adet üst sınır
    if parca.adet > ADET_MAX:
        errors.append(f"Adet {ADET_MAX}'dan büyük olamaz (girilen: {parca.adet})")

    # 7. Kalite kontrolü
    if parca.kalite.upper() not in {k.upper() for k in VALID_KALITELER}:
        warning = f"⚠ '{parca.kalite}' bilinen bir çelik kalitesi değil."
        if strict:
            errors.append(warning)

    return errors


def validate_parca_dict(
    parca_data: Dict[str, Any],
    *,
    mevcut_parcalar: List[Dict[str, Any]] = None,
    stok_boylari: Dict[str, int] = None,
    strict: bool = False
) -> List[str]:
    """
    Dict formatındaki parça verisini doğrular (eski API uyumluluğu için).

    Args:
        parca_data: {"poz": str, "cinsi": str, "uzunluk": int, "adet": int, ...}
        mevcut_parcalar: Mevcut parçalar (dict listesi)
        stok_boylari: {profil: stok_boyu}
        strict: Sıkı doğrulama

    Returns:
        Hata mesajları listesi
    """
    try:
        parca = ParcaItem(**parca_data)

        # Mevcut parçaları ParcaItem'a çevir
        mevcut_items = None
        if mevcut_parcalar:
            try:
                mevcut_items = [ParcaItem(**p) for p in mevcut_parcalar]
            except Exception:
                pass

        return validate_parca(
            parca,
            mevcut_parcalar=mevcut_items,
            stok_boylari=stok_boylari,
            strict=strict
        )
    except (ValueError, TypeError) as e:
        return [f"Parça verisi geçersiz: {e}"]


# ─────────────────────────────────────────────────
#  PROJE VERİSİ DOĞRULAMA
# ─────────────────────────────────────────────────

def validate_proje_data(
    data: Dict[str, Any],
    *,
    strict: bool = False
) -> List[str]:
    """
    Tüm proje verisini toplu olarak doğrular.

    Args:
        data: JSON dict {"stok": [...], "parcalar": [...], "ayarlar": {...}, ...}
        strict: Uyarıları da hata olarak döner

    Returns:
        Tüm hataların birleştirilmiş listesi

    Examples:
        >>> data = {
        ...     "stok": [{"cinsi": "IPE200", "stok_boyu": 6000, "adet": 10}],
        ...     "parcalar": [{"cinsi": "IPE200", "poz": "A1", "uzunluk": 2500, "adet": 8}],
        ...     "ayarlar": {"fire_payi": 3},
        ...     "proje": {"proje_ismi": "Test Projesi"}
        ... }
        >>> errors = validate_proje_data(data)
        >>> len(errors)
        0
    """
    all_errors = []

    try:
        # Proje verisini parse et (dataclass validation tetiklenir)
        proje = ProjeData.from_dict(data)
    except (ValueError, TypeError) as e:
        return [f"Proje verisi yapısal olarak geçersiz: {e}"]

    # Stok kayıtlarını doğrula
    for i, stok in enumerate(proje.stok, 1):
        stok_errors = validate_stok(stok, strict=strict)
        if stok_errors:
            all_errors.extend([f"Stok #{i} ({stok.cinsi}): {err}" for err in stok_errors])

    # Stok boylari mapping oluştur
    stok_boylari: Dict[str, int] = {}
    for stok in proje.stok:
        if stok.cinsi not in stok_boylari:
            stok_boylari[stok.cinsi] = stok.stok_boyu
        else:
            # Aynı profil için en büyük stok boyunu tut
            stok_boylari[stok.cinsi] = max(stok_boylari[stok.cinsi], stok.stok_boyu)

    # Parça kayıtlarını doğrula
    for i, parca in enumerate(proje.parcalar, 1):
        # Bu parçanın kendisi hariç diğer parçalarla karşılaştır
        other_parcalar = [p for j, p in enumerate(proje.parcalar) if j != (i - 1)]

        parca_errors = validate_parca(
            parca,
            mevcut_parcalar=other_parcalar,
            stok_boylari=stok_boylari,
            strict=strict
        )
        if parca_errors:
            all_errors.extend([f"Parça #{i} ({parca.poz}): {err}" for err in parca_errors])

    return all_errors


# ─────────────────────────────────────────────────
#  STOK-PARÇA UYUMLULUK KONTROLÜ
# ─────────────────────────────────────────────────

def check_stock_part_compatibility(
    parcalar: List[ParcaItem],
    stok: List[StokItem]
) -> Dict[str, Any]:
    """
    Stok ve parça listesi arasındaki uyumsuzlukları tespit eder.

    Args:
        parcalar: Parça listesi
        stok: Stok listesi

    Returns:
        {
            "eksik_profil": [(profil, kalite), ...],  # Stokta hiç yok
            "eksik_kalite": [(profil, kalite, mevcut_kaliteler), ...],  # Profil var, kalite yok
            "uyumlu": [(profil, kalite), ...],  # Her şey OK
            "tamam": bool  # True = tüm parçalar için stok mevcut
        }

    Examples:
        >>> stok_listesi = [StokItem(cinsi="IPE200", stok_boyu=6000, adet=10, kalite="S235JR")]
        >>> parca_listesi = [ParcaItem(cinsi="IPE200", poz="A1", uzunluk=2500, adet=8, kalite="S235JR")]
        >>> sonuc = check_stock_part_compatibility(parca_listesi, stok_listesi)
        >>> sonuc["tamam"]
        True
    """
    eksik_profil: List[Tuple[str, str]] = []
    eksik_kalite: List[Tuple[str, str, Set[str]]] = []
    uyumlu: List[Tuple[str, str]] = []

    # Stok indeksini oluştur: {(profil, kalite): toplam_adet}
    stok_index: Dict[Tuple[str, str], int] = {}
    stok_kaliteler: Dict[str, Set[str]] = {}

    for s in stok:
        key = (s.cinsi, s.kalite)
        stok_index[key] = stok_index.get(key, 0) + s.adet
        stok_kaliteler.setdefault(s.cinsi, set()).add(s.kalite)

    # Parça kombinasyonlarını topla
    parca_kombinasyonlar: Set[Tuple[str, str]] = {
        (p.cinsi, p.kalite) for p in parcalar
    }

    # Uyumluluğu kontrol et
    for (profil, kalite) in sorted(parca_kombinasyonlar):
        if profil not in stok_kaliteler:
            # Profil hiç stokta yok
            eksik_profil.append((profil, kalite))
        elif kalite not in stok_kaliteler[profil]:
            # Profil var ama kalite yok
            mevcut_kaliteler = stok_kaliteler[profil]
            eksik_kalite.append((profil, kalite, mevcut_kaliteler))
        else:
            # Her şey OK
            uyumlu.append((profil, kalite))

    return {
        "eksik_profil": eksik_profil,
        "eksik_kalite": eksik_kalite,
        "uyumlu": uyumlu,
        "tamam": len(eksik_profil) == 0 and len(eksik_kalite) == 0,
    }


def check_stock_part_compatibility_dict(
    parcalar: List[Dict[str, Any]],
    stok: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Dict formatındaki stok-parça uyumluluğunu kontrol eder (eski API).

    Args:
        parcalar: Parça dict listesi
        stok: Stok dict listesi

    Returns:
        Uyumluluk raporu (check_stock_part_compatibility ile aynı format)
    """
    try:
        parca_items = [ParcaItem(**p) for p in parcalar]
        stok_items = [StokItem(**s) for s in stok]
        return check_stock_part_compatibility(parca_items, stok_items)
    except Exception as e:
        return {
            "eksik_profil": [],
            "eksik_kalite": [],
            "uyumlu": [],
            "tamam": False,
            "error": str(e)
        }
