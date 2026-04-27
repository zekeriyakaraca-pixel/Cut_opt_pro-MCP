import os
import json

# ─────────────────────────────────────────────
#  DOSYA YOLLARI
# ─────────────────────────────────────────────

def get_appdata_dir():
    """Kullanıcıya özel, yazılabilir veri dizini (Windows AppData)."""
    import pathlib
    # Windows'ta LOCALAPPDATA, yoksa HOME/.local/share
    root = os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
    path = os.path.join(root, "CutOptPro")
    pathlib.Path(path).mkdir(parents=True, exist_ok=True)
    return path

# 1. Kaynak Dizin (Salt-okunur program dosyaları)
# PyInstaller paketinde _internal klasörünü, normalde proje kökünü işaret eder.
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 2. Kullanıcı Veri Dizini (Yazılabilir)
USER_DATA_DIR = get_appdata_dir()

# 3. Dosyalar (Yeni Konum)
DATA_FILE       = os.path.join(USER_DATA_DIR, "stok_data.json")
STOK_EXCEL_FILE = os.path.join(USER_DATA_DIR, "stok.xlsx")
PROFIL_DB_FILE  = os.path.join(USER_DATA_DIR, "profil_database.json")
BACKUP_DIR      = os.path.join(USER_DATA_DIR, "yedekler")
PROJELER_DIR    = os.path.join(USER_DATA_DIR, "projeler")
APP_CONFIG_FILE = os.path.join(USER_DATA_DIR, "app_config.json")
LICENSE_FILE    = os.path.join(USER_DATA_DIR, "license.lic")

# 4. Eski Konumlar (Migration için)
LEGACY_BASE_DIR = BASE_DIR
LEGACY_DATA_FILE       = os.path.join(LEGACY_BASE_DIR, "stok_data.json")
LEGACY_STOK_EXCEL_FILE = os.path.join(LEGACY_BASE_DIR, "stok.xlsx")
LEGACY_PROFIL_DB_FILE  = os.path.join(LEGACY_BASE_DIR, "profil_database.json")
LEGACY_PROJELER_DIR    = os.path.join(LEGACY_BASE_DIR, "projeler")
LEGACY_LICENSE_FILE    = os.path.join(LEGACY_BASE_DIR, "license.lic")

MAX_YEDEK       = 20   # Saklanacak maksimum yedek sayısı

# ─────────────────────────────────────────────
#  RENK TEMASI — Antrasit + Çelik Mavisi
# ─────────────────────────────────────────────
# CutOpt Pro — Renk Teması (logo: lacivert + mavi + turuncu)
RENKLER = {
    "bg":        "#0d1421",   # Logo arka plan laciverd
    "surface":   "#131c2e",   # Kart yüzeyi
    "surface2":  "#1a2540",   # Input / ikinci yüzey
    "accent":    "#1e90d4",   # Logo mavisi (primary)
    "accent2":   "#56c8f5",   # Açık mavi (vurgu / ikincil)
    "orange":    "#f97316",   # Logo turuncusu (özel vurgu)
    "danger":    "#e05252",   # Hata kırmızısı
    "success":   "#34d399",   # Başarı yeşili
    "text":      "#e8edf5",   # Ana metin
    "text2":     "#6b82a0",   # İkincil / soluk metin
    "border":    "#1e3050",   # Kenarlık
    "row_odd":   "#0f1929",   # Tablo tek satır
    "row_even":  "#131c2e",   # Tablo çift satır
    "header_bg": "#0a1020",   # Tablo başlık
}

# ─────────────────────────────────────────────
#  AÇIK TEMA — Light Renk Paleti
# ─────────────────────────────────────────────
LIGHT_RENKLER = {
    "bg":        "#f0f2f5",   # Açık gri arka plan
    "surface":   "#ffffff",   # Kart yüzeyi
    "surface2":  "#e8ecf0",   # Input / ikinci yüzey
    "accent":    "#1565c0",   # Koyu mavi (primary)
    "accent2":   "#1976d2",   # Orta mavi (vurgu / ikincil)
    "orange":    "#e65100",   # Turuncu (özel vurgu)
    "danger":    "#c62828",   # Hata kırmızısı
    "success":   "#2e7d32",   # Başarı yeşili
    "text":      "#1a1a2e",   # Ana metin
    "text2":     "#546e7a",   # İkincil / soluk metin
    "border":    "#cfd8dc",   # Kenarlık
    "row_odd":   "#f5f7fa",   # Tablo tek satır
    "row_even":  "#ffffff",   # Tablo çift satır
    "header_bg": "#e3f2fd",   # Tablo başlık
}

# ─────────────────────────────────────────────
#  PROFİL DATABASE
# ─────────────────────────────────────────────
def load_profil_db():
    # Önce AppData içindeki veritabanını dene (kullanıcı güncellemiş olabilir)
    if os.path.exists(PROFIL_DB_FILE):
        db_path = PROFIL_DB_FILE
    # Yoksa programla birlikte gelen salt-okunur veritabanını dene
    elif os.path.exists(os.path.join(BASE_DIR, "profil_database.json")):
        db_path = os.path.join(BASE_DIR, "profil_database.json")
    else:
        db_path = None

    if db_path:
        try:
            with open(db_path, "r", encoding="utf-8") as f:
                return json.load(f).get("profiller", [])
        except Exception:
            pass

    # Fallback — temel liste
    return [{"kod": k, "tanim": k, "kg_m": 0.0, "tip": "Diğer"} for k in [
        "IPE100","IPE200","HEA200","HEB200","UPN200",
        "L100*10","RHS100x100x4","CHS88.9x4","PL10","Diğer"
    ]]

PROFIL_DB = load_profil_db()

# Tüm kodlar (Combobox için)
PROFIL_STANDARTLARI = [p["kod"] for p in PROFIL_DB]

# Tip bazlı gruplu yapı: {"IPE": ["IPE80","IPE100",...], "HEA": [...], ...}
PROFIL_GRUPLARI = {}
for _p in PROFIL_DB:
    _tip = _p.get("tip", "Diğer")
    PROFIL_GRUPLARI.setdefault(_tip, []).append(_p["kod"])

# Tip sıralaması (Combobox gruplama için)
TIP_SIRASI = [
    "IPE", "IPEA",
    "HEA", "HEB", "HEM",
    "INP", "UPN", "UAP",
    "T Profil",
    "Köşebent", "Köşebent (Eşit Olmayan)",
    "RHS", "CHS",
    "Lama", "Çubuk", "Levha", "Diğer"
]

# kg/m arama dict'i — hızlı erişim
PROFIL_KG_M = {p["kod"]: p["kg_m"] for p in PROFIL_DB}


def normalize_kod(kod: str) -> str:
    """
    CHS/RHS profil kodlarında tüm yazım varyasyonlarını tek forma indirgeyip
    karşılaştırmada kullanılır.

    Desteklenen varyasyonlar:
      Ayraç  : x / X / *          → X
      Ondalık: virgül (,) → nokta (.)   (CHS42,4x2,6 → CHS42.4X2.6)
      Büyük/küçük harf bağımsız
      Gereksiz .0 soneği temizleme (x4.0 → x4)

    Örnekler:
      CHS42.4x2.6   → CHS42.4X2.6
      CHS42.4X2.6   → CHS42.4X2.6
      CHS42.4*2.6   → CHS42.4X2.6
      CHS42,4x2,6   → CHS42.4X2.6   ← virgüllü ondalık
      CHS42,4X2,6   → CHS42.4X2.6
      CHS42,4*2,6   → CHS42.4X2.6
      chs42.4x2.6   → CHS42.4X2.6   ← küçük harf
      RHS100x50x4   → RHS100X50X4
      RHS100*50*4   → RHS100X50X4
      RHS100,50,4   → (hata olur — virgül sadece ondalık için)
      L100*10       → L100X10
      L100x10       → L100X10
      IPE200        → IPE200        (değişmez)
    """
    if not kod:
        return ""
    import re
    s = str(kod).strip()
    # 1. CHS/RHS için virgüllü ondalık → nokta
    #    "CHS42,4x2,6" → "CHS42.4x2.6"
    #    Sadece rakamlar arasındaki virgülleri değiştir (ondalık ayraç)
    s = re.sub(r"(?<=\d),(?=\d)", ".", s)
    # 2. Büyük harf
    s = s.upper()
    # 3. Ayraç normalizasyonu: x / X / * → X
    s = re.sub(r"[xX*]", "X", s)
    # 4. Ayraç sonrasındaki gereksiz .0 kaldır (X4.0 → X4, ama 42.4 dokunma)
    s = re.sub(r"(?<=X)(\d+)\.0(?!\d)", r"\1", s)
    return s


# Normalize edilmiş hızlı arama tablosu
_PROFIL_KG_M_NORM = {normalize_kod(k): v for k, v in PROFIL_KG_M.items()}
_PROFIL_DB_NORM   = {normalize_kod(p["kod"]): p for p in PROFIL_DB}


def find_closest_profil(cinsi: str) -> str | None:
    """Bilinmeyen bir profil kodu için veritabanındaki en yakın eşleşmeyi bulur."""
    import difflib
    norm_cinsi = normalize_kod(cinsi)
    # 1. Normalize edilmiş anahtarlar içinde ara
    matches = difflib.get_close_matches(norm_cinsi, _PROFIL_DB_NORM.keys(), n=1, cutoff=0.7)
    if matches:
        return _PROFIL_DB_NORM[matches[0]]["kod"]
    # 2. Orijinal kodlar içinde ara
    matches = difflib.get_close_matches(cinsi.upper(), PROFIL_STANDARTLARI, n=1, cutoff=0.7)
    return matches[0] if matches else None


def get_kg_m(cinsi: str) -> float:
    """Profil koduna göre kg/m değeri döner.

    Arama sırası:
    1. Tam eşleşme
    2. Normalize eşleşme (X/x/* ve büyük/küçük harf bağımsız)
    3. Bulunamazsa 0.0
    """
    if not cinsi:
        return 0.0
    if cinsi in PROFIL_KG_M:
        return PROFIL_KG_M[cinsi]
    return _PROFIL_KG_M_NORM.get(normalize_kod(cinsi), 0.0)


def get_tip(cinsi: str) -> str:
    """Profil koduna göre tip döner (örn. 'IPE', 'HEA', 'Köşebent')."""
    p = _PROFIL_DB_NORM.get(normalize_kod(cinsi))
    return p.get("tip", "Diğer") if p else "Diğer"


def get_tanim(cinsi: str) -> str:
    """Profil koduna göre tanım döner (örn. 'IPE 200')."""
    p = _PROFIL_DB_NORM.get(normalize_kod(cinsi))
    return p.get("tanim", cinsi) if p else cinsi


def profil_listesi_gruplu() -> list:
    """Tip başlıkları arasına ayraç koyarak düz liste döner.
    Combobox'larda gruplu görünüm için kullanılır.
    Örnek: ['─── IPE ───', 'IPE80', 'IPE100', ..., '─── HEA ───', ...]
    """
    sonuc = []
    for tip in TIP_SIRASI:
        kodlar = PROFIL_GRUPLARI.get(tip, [])
        if kodlar:
            sonuc.append(f"─── {tip} ───")
            sonuc.extend(kodlar)
    # Listede olmayan tipler
    for tip, kodlar in PROFIL_GRUPLARI.items():
        if tip not in TIP_SIRASI:
            sonuc.append(f"─── {tip} ───")
            sonuc.extend(kodlar)
    return sonuc


# ─────────────────────────────────────────────
#  PROFİL TİPİNE GÖRE STANDART BOYLAR
# ─────────────────────────────────────────────
def profil_tip_belirle(cinsi: str) -> str:
    """Profil kodundan standart boy tipini döner."""
    cinsi = cinsi.upper().strip()
    if cinsi.startswith("CHS"):                             return "CHS"
    if cinsi.startswith("L") and ("*" in cinsi):            return "L"
    if cinsi.startswith("RHS"):                             return "RHS"
    if cinsi.startswith("FB") or cinsi.startswith("PL"):    return "LAMA"
    if cinsi.startswith("RD") or cinsi.startswith("SQ"):    return "CUBUK"
    return "PROFIL"   # IPE, IPEA, HEA, HEB, HEM, INP, UPN, UAP, T Profil, vs.


STANDART_BOYLAR_TIPLER = {
    "PROFIL": [6000, 9000, 10000, 12000, 14000, 15000],
    "CHS":    [6000, 12000],
    "L":      [6000, 9000, 12000],
    "RHS":    [6000, 9000, 12000],
    "LAMA":   [6000, 12000],
    "CUBUK":  [3000, 6000],
}
