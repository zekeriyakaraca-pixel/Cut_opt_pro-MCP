import json
import logging
import os
import re
import shutil
import tempfile
from datetime import datetime

# openpyxl opsiyonel - Excel özellikleri için gerekli
try:
    from openpyxl import Workbook, load_workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    _EXCEL_AVAILABLE = True
except ImportError:
    _EXCEL_AVAILABLE = False
    # Excel özelliklerini kullanan fonksiyonlar ImportError fırlatacak

from backend.config import DATA_FILE, STOK_EXCEL_FILE, BACKUP_DIR, MAX_YEDEK, PROJELER_DIR, APP_CONFIG_FILE
# log geç-import: log.py CONFIG'e bağlı, döngüsel import önlemi
def _log():
    from backend.log import log
    return log

# ─────────────────────────────────────────────
#  AKTİF PROJE DİZİNİ (V7 — Çoklu Proje)
# ─────────────────────────────────────────────
_aktif_proje_dir: str | None = None


def set_aktif_proje(proje_dir: str | None) -> None:
    """Aktif proje dizinini ayarlar. Tüm veri işlemleri bu dizini kullanır."""
    global _aktif_proje_dir
    _aktif_proje_dir = proje_dir


def _veri_dosya() -> str:
    return os.path.join(_aktif_proje_dir, "stok_data.json") if _aktif_proje_dir else DATA_FILE


def _stok_excel_dosya() -> str:
    return os.path.join(_aktif_proje_dir, "stok.xlsx") if _aktif_proje_dir else STOK_EXCEL_FILE


def _yedek_klasoru() -> str:
    return os.path.join(_aktif_proje_dir, "yedekler") if _aktif_proje_dir else BACKUP_DIR


# ─────────────────────────────────────────────
#  YEDEKLEME
# ─────────────────────────────────────────────
def yedek_al(etiket: str = "acilis") -> str | None:
    """stok_data.json ve stok.xlsx dosyalarını yedekler/yedekler klasörüne kopyalar.
    etiket: 'acilis' | 'manuel' | 'temizle_oncesi' | özel metin
    Döner: yedek klasörünün adı (str) veya None (yedeklenecek bir şey yoksa)
    """
    veri_dosya  = _veri_dosya()
    stok_excel  = _stok_excel_dosya()
    backup_dir  = _yedek_klasoru()

    if not os.path.exists(veri_dosya):
        return None                      # Hiç veri yok, yedeklenecek bir şey yok

    # Verinin gerçekten dolu olup olmadığını kontrol et
    try:
        with open(veri_dosya, encoding="utf-8") as f:
            d = json.load(f)
        if not d.get("stok") and not d.get("parcalar"):
            return None                  # Boş veri, yedek almaya gerek yok
    except Exception as e:
        _log().error(f"yedek_al hatasi: {e}")
        return None

    os.makedirs(backup_dir, exist_ok=True)

    zaman    = datetime.now().strftime("%Y%m%d_%H%M%S")
    klasor   = os.path.join(backup_dir, f"{zaman}_{etiket}")
    os.makedirs(klasor, exist_ok=True)

    # stok_data.json'u kopyala
    shutil.copy2(veri_dosya, os.path.join(klasor, "stok_data.json"))

    # stok.xlsx varsa onu da kopyala
    if os.path.exists(stok_excel):
        shutil.copy2(stok_excel, os.path.join(klasor, "stok.xlsx"))

    # Yedek meta verisi — kim ne zaman ne için
    meta = {
        "tarih":  datetime.now().strftime("%d.%m.%Y %H:%M:%S"),
        "etiket": etiket,
        "stok_sayisi":   len(d.get("stok", [])),
        "parca_sayisi":  len(d.get("parcalar", [])),
        "proje_ismi":    d.get("proje", {}).get("proje_ismi", ""),
    }
    with open(os.path.join(klasor, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    # Eski yedekleri temizle — MAX_YEDEK'ten fazlasını sil
    _eski_yedekleri_temizle(backup_dir)

    return os.path.basename(klasor)


def _eski_yedekleri_temizle(backup_dir: str = None):
    """BACKUP_DIR içinde MAX_YEDEK'ten fazla yedek varsa en eskileri siler."""
    bd = backup_dir or _yedek_klasoru()
    if not os.path.isdir(bd):
        return
    klasorler = sorted([
        d for d in os.listdir(bd)
        if os.path.isdir(os.path.join(bd, d))
    ])
    fazla = len(klasorler) - MAX_YEDEK
    for k in klasorler[:fazla]:
        try:
            shutil.rmtree(os.path.join(bd, k))
        except Exception:
            pass


def yedekleri_listele() -> list[dict]:
    """Mevcut yedekleri yeniden eskiye sıralı liste olarak döner.
    Her eleman: {"klasor", "tarih", "etiket", "stok_sayisi", "parca_sayisi", "proje_ismi"}
    """
    backup_dir = _yedek_klasoru()
    if not os.path.isdir(backup_dir):
        return []
    sonuc = []
    for klasor_adi in sorted(os.listdir(backup_dir), reverse=True):
        klasor_yolu = os.path.join(backup_dir, klasor_adi)
        if not os.path.isdir(klasor_yolu):
            continue
        meta_dosya = os.path.join(klasor_yolu, "meta.json")
        if os.path.exists(meta_dosya):
            try:
                with open(meta_dosya, encoding="utf-8") as f:
                    meta = json.load(f)
            except Exception:
                meta = {}
        else:
            meta = {}
        sonuc.append({
            "klasor":       klasor_adi,
            "klasor_yolu":  klasor_yolu,
            "tarih":        meta.get("tarih", klasor_adi[:15]),
            "etiket":       meta.get("etiket", "-"),
            "stok_sayisi":  meta.get("stok_sayisi", "-"),
            "parca_sayisi": meta.get("parca_sayisi", "-"),
            "proje_ismi":   meta.get("proje_ismi", "-"),
        })
    return sonuc


def yedekten_yukle(klasor_yolu: str) -> dict:
    """Seçilen yedekten veriyi yükler ve döner (kaydetmez — çağıran kaydeder)."""
    veri_dosya = os.path.join(klasor_yolu, "stok_data.json")
    if not os.path.exists(veri_dosya):
        raise FileNotFoundError(f"Yedekte stok_data.json bulunamadı: {klasor_yolu}")
    try:
        with open(veri_dosya, encoding="utf-8") as f:
            d = json.load(f)
        return _veri_doldur(d)
    except json.JSONDecodeError as e:
        _log().error(f"yedekten_yukle — JSON bozuk [{klasor_yolu}]: {e}")
        raise RuntimeError(f"Yedek dosyası bozuk (JSON hatası): {e}") from e
    except OSError as e:
        _log().error(f"yedekten_yukle — dosya okunamadı [{klasor_yolu}]: {e}")
        raise RuntimeError(f"Yedek dosyası okunamadı: {e}") from e


# ─────────────────────────────────────────────
#  JSON VERİ
# ─────────────────────────────────────────────
def _varsayilan_veri():
    return {
        "stok": [], "parcalar": [],
        "ayarlar": {"fire_payi": 3},
        "proje":   {"proje_ismi": "Proje 1", "firma_ismi": "",
                    "yuklenici_firma": "", "hazirlayan": ""},
    }

def _veri_doldur(d):
    """Eksik anahtarları varsayılan değerlerle doldurur."""
    try:
        if not isinstance(d, dict):
            _log().warning("_veri_doldur: veri dict değil, varsayılan döndü")
            return _varsayilan_veri()
        if "stok"      not in d: d["stok"]     = []
        if "parcalar"  not in d: d["parcalar"] = []
        if "ayarlar"   not in d: d["ayarlar"]  = {"fire_payi": 3}
        if not isinstance(d["ayarlar"], dict):  d["ayarlar"] = {"fire_payi": 3}
        if "fire_payi" not in d["ayarlar"]:     d["ayarlar"]["fire_payi"] = 3
        if "proje"     not in d: d["proje"]    = {"proje_ismi": "Proje 1",
                                                   "firma_ismi": "",
                                                   "yuklenici_firma": "",
                                                   "hazirlayan": ""}
        return d
    except Exception as e:
        _log().error(f"_veri_doldur hatası: {e}")
        return _varsayilan_veri()

def load_data():
    """JSON veri dosyasını yükler. Bozuk/eksik dosyada varsayılan döner."""
    veri_dosya = _veri_dosya()
    stok_excel = _stok_excel_dosya()

    if os.path.exists(veri_dosya):
        try:
            with open(veri_dosya, "r", encoding="utf-8") as f:
                d = json.load(f)
            d = _veri_doldur(d)
            _log().info(f"Veri yuklendi: {len(d.get('stok',[]))} stok, {len(d.get('parcalar',[]))} parca")
        except json.JSONDecodeError as e:
            _log().error(f"JSON bozuk — varsayilan veri kullaniliyor: {e}")
            d = _varsayilan_veri()
        except Exception as e:
            _log().error(f"Veri okunamadi — varsayilan veri kullaniliyor: {e}")
            d = _varsayilan_veri()
    else:
        d = _varsayilan_veri()
        _log().info("Veri dosyasi yok — yeni veritabani olusturuldu")

    # stok.xlsx varsa onu tercih et
    if os.path.exists(stok_excel):
        try:
            stok_excel_veri = load_stok_excel()
            if stok_excel_veri:
                d["stok"] = stok_excel_veri
                _log().info(f"stok.xlsx'ten {len(stok_excel_veri)} stok satiri yuklendi")
        except Exception as e:
            _log().warning(f"stok.xlsx okunamadi, JSON stoku kullaniliyor: {e}")
    return d

def save_data(data):
    """JSON verisini atomik olarak kaydeder (temp→rename — yarım yazma riski yok)."""
    veri_dosya = _veri_dosya()
    try:
        dirpath = os.path.dirname(veri_dosya)
        os.makedirs(dirpath, exist_ok=True)
        # Aynı disk bölümünde geçici dosya oluştur → rename atomik olsun
        fd, tmp_path = tempfile.mkstemp(dir=dirpath, suffix=".tmp", prefix="stok_data_")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, veri_dosya)   # atomik rename
            _log().debug(f"Veri kaydedildi: {len(data.get('stok',[]))} stok, {len(data.get('parcalar',[]))} parca")
        except Exception:
            # Temp dosya temizliği
            try: os.unlink(tmp_path)
            except Exception: pass
            raise
    except Exception as e:
        _log().error(f"save_data hatasi: {e}")
        raise

def sync_stok(data):
    """JSON ve stok.xlsx'i aynı anda günceller."""
    save_data(data)
    try:
        save_stok_excel(data.get("stok", []))
    except Exception as e:
        _log().warning(f"stok.xlsx yazma hatasi (JSON kaydedildi): {e}")

# ─────────────────────────────────────────────
#  STOK EXCEL — OKUMA
# ─────────────────────────────────────────────
def load_stok_excel():
    """Aktif projenin stok.xlsx dosyasından stok verilerini okur."""
    dosya = _stok_excel_dosya()
    if not os.path.exists(dosya):
        return []
    try:
        wb = load_workbook(dosya, data_only=True)
        ws = wb.active
        stok = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            if row[0] is None:
                continue
            try:
                stok.append({
                    "cinsi":     str(row[0]).strip(),
                    "stok_boyu": int(float(str(row[1]))),
                    "adet":      int(float(str(row[2]))),
                    "kalite":    str(row[3]).strip() if row[3] else "S235JR",
                    "tarih":     str(row[4]).strip() if row[4] else datetime.now().strftime("%d.%m.%Y"),
                    "notlar":    str(row[5]).strip() if len(row) > 5 and row[5] else "",
                })
            except:
                pass
        return stok
    except Exception as e:
        raise RuntimeError(f"stok.xlsx okunurken hata: {e}")

def load_stok_excel_from(dosya_yolu):
    """Herhangi bir Excel dosyasından stok satırlarını okur."""
    wb = load_workbook(dosya_yolu, data_only=True)
    ws = wb.active
    stok = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        if row[0] is None or str(row[0]).strip() == "":
            continue
        try:
            stok.append({
                "cinsi":     str(row[0]).strip(),
                "stok_boyu": int(float(str(row[1]))),
                "adet":      int(float(str(row[2]))),
                "kalite":    str(row[3]).strip() if row[3] else "S235JR",
                "tarih":     str(row[4]).strip() if row[4] else datetime.now().strftime("%d.%m.%Y"),
                "notlar":    str(row[5]).strip() if len(row) > 5 and row[5] else "",
            })
        except:
            pass
    return stok

# ─────────────────────────────────────────────
#  STOK EXCEL — YAZMA
# ─────────────────────────────────────────────
def save_stok_excel(stok_listesi):
    """Stok listesini aktif projenin stok.xlsx olarak kaydeder."""
    dosya = _stok_excel_dosya()
    thin = Side(style="thin", color="CCCCCC")
    def bd(): return Border(left=thin, right=thin, top=thin, bottom=thin)
    def ct(): return Alignment(horizontal="center", vertical="center")

    wb = Workbook()
    ws = wb.active
    ws.title = "Stok"
    ws.sheet_view.showGridLines = False

    basliklar   = ["Profil Cinsi", "Stok Boyu (mm)", "Adet", "Kalite", "Tarih", "Notlar", "Birim Fiyat (TL/m)"]
    genislikler = [20, 16, 10, 12, 14, 30, 18]
    for ci, (b, g) in enumerate(zip(basliklar, genislikler), 1):
        c = ws.cell(row=1, column=ci, value=b)
        c.font      = Font(name="Arial", bold=True, color="FFFFFF", size=10)
        c.fill      = PatternFill("solid", start_color="2d7dd2", fgColor="2d7dd2")
        c.alignment = ct()
        c.border    = bd()
        ws.column_dimensions[get_column_letter(ci)].width = g
    ws.row_dimensions[1].height = 24

    for ri, s in enumerate(stok_listesi, 2):
        bg   = "f0f4f8" if ri % 2 == 0 else "FFFFFF"
        fiyat = s.get("fiyat_m", 0)
        vals = [s.get("cinsi",""), s.get("stok_boyu",""), s.get("adet",""),
                s.get("kalite","S235JR"), s.get("tarih",""), s.get("notlar",""),
                fiyat if fiyat else ""]
        for ci, v in enumerate(vals, 1):
            c = ws.cell(row=ri, column=ci, value=v)
            c.font      = Font(name="Arial", size=9)
            c.fill      = PatternFill("solid", start_color=bg, fgColor=bg)
            c.alignment = ct()
            c.border    = bd()
        ws.row_dimensions[ri].height = 20

    info_row = len(stok_listesi) + 3
    ws.merge_cells(f"A{info_row}:G{info_row}")
    c = ws.cell(row=info_row, column=1,
        value="Bu dosyayi Excel ile duzenleyebilirsiniz. Program acikken 'Excel'den Yukle' butonuna basin.")
    c.font      = Font(name="Arial", size=8, italic=True, color="888888")
    c.alignment = Alignment(horizontal="left", vertical="center")

    wb.save(dosya)


# ─────────────────────────────────────────────
#  PROJE YÖNETİMİ (V7 — Çoklu Proje)
# ─────────────────────────────────────────────
def _guvenli_klasor_adi(ad: str) -> str:
    """Proje adını dosya sistemi için güvenli klasör adına çevirir."""
    s = re.sub(r'[\\/:*?"<>|]', '_', ad.strip())
    s = re.sub(r'\s+', '_', s)
    return s or "Proje"


def load_app_config() -> dict:
    """app_config.json yükler. Döner: {"aktif_proje": "<klasor_yolu>", ...}"""
    if os.path.exists(APP_CONFIG_FILE):
        try:
            with open(APP_CONFIG_FILE, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_app_config(config: dict) -> None:
    """app_config.json kaydeder."""
    try:
        with open(APP_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
    except Exception as e:
        _log().error(f"save_app_config hatasi: {e}")


def proje_listesi() -> list[dict]:
    """Tüm projeleri listeler.
    Döner: [{"klasor_adi", "klasor_yolu", "ad", "stok_sayisi", "parca_sayisi"}]
    """
    if not os.path.isdir(PROJELER_DIR):
        return []
    sonuc = []
    for klasor_adi in sorted(os.listdir(PROJELER_DIR)):
        klasor_yolu = os.path.join(PROJELER_DIR, klasor_adi)
        if not os.path.isdir(klasor_yolu):
            continue
        veri_dosya   = os.path.join(klasor_yolu, "stok_data.json")
        ad           = klasor_adi
        stok_sayisi  = 0
        parca_sayisi = 0
        if os.path.exists(veri_dosya):
            try:
                with open(veri_dosya, encoding="utf-8") as f:
                    d = json.load(f)
                ad           = d.get("proje", {}).get("proje_ismi", klasor_adi) or klasor_adi
                stok_sayisi  = len(d.get("stok", []))
                parca_sayisi = len(d.get("parcalar", []))
            except Exception:
                pass
        sonuc.append({
            "klasor_adi":  klasor_adi,
            "klasor_yolu": klasor_yolu,
            "ad":          ad,
            "stok_sayisi": stok_sayisi,
            "parca_sayisi": parca_sayisi,
        })
    return sonuc


def yeni_proje(proje_adi: str) -> str:
    """Yeni bir proje oluşturur. Döner: proje klasör yolu."""
    os.makedirs(PROJELER_DIR, exist_ok=True)
    guvenli     = _guvenli_klasor_adi(proje_adi)
    klasor_yolu = os.path.join(PROJELER_DIR, guvenli)
    # Benzersiz klasör adı bul
    if os.path.exists(klasor_yolu):
        i = 2
        while os.path.exists(os.path.join(PROJELER_DIR, f"{guvenli}_{i}")):
            i += 1
        klasor_yolu = os.path.join(PROJELER_DIR, f"{guvenli}_{i}")
    os.makedirs(klasor_yolu)
    # Varsayılan veriyi yaz
    veri = _varsayilan_veri()
    veri["proje"]["proje_ismi"] = proje_adi
    with open(os.path.join(klasor_yolu, "stok_data.json"), "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=2)
    _log().info(f"Yeni proje oluşturuldu: {proje_adi} → {klasor_yolu}")
    return klasor_yolu


def sil_proje(klasor_yolu: str) -> None:
    """Projeyi kalıcı olarak siler."""
    if os.path.isdir(klasor_yolu):
        shutil.rmtree(klasor_yolu)
        _log().info(f"Proje silindi: {klasor_yolu}")


def proje_yeniden_adlandir(eski_klasor: str, yeni_ad: str) -> str:
    """Proje adını değiştirir; klasörü ve stok_data.json'u günceller.
    Döner: yeni klasör yolu.
    """
    # stok_data.json'daki proje adını güncelle
    veri_dosya = os.path.join(eski_klasor, "stok_data.json")
    if os.path.exists(veri_dosya):
        try:
            with open(veri_dosya, encoding="utf-8") as f:
                d = json.load(f)
            if "proje" not in d:
                d["proje"] = {}
            d["proje"]["proje_ismi"] = yeni_ad
            with open(veri_dosya, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=2)
        except Exception as e:
            _log().error(f"proje_yeniden_adlandir — JSON güncelleme hatası: {e}")

    # Klasörü yeniden adlandır
    guvenli     = _guvenli_klasor_adi(yeni_ad)
    yeni_klasor = os.path.join(PROJELER_DIR, guvenli)
    if yeni_klasor != eski_klasor:
        if os.path.exists(yeni_klasor):
            i = 2
            while os.path.exists(os.path.join(PROJELER_DIR, f"{guvenli}_{i}")):
                i += 1
            yeni_klasor = os.path.join(PROJELER_DIR, f"{guvenli}_{i}")
        os.rename(eski_klasor, yeni_klasor)
    _log().info(f"Proje yeniden adlandırıldı: {eski_klasor} → {yeni_klasor}")
    return yeni_klasor


def migrate_legacy_data() -> str | None:
    """Eski tek-proje yapısını (stok_data.json kök dizinde) yeni çoklu-proje
    yapısına taşır. Döner: yeni proje_dir veya None (taşınacak veri yoksa).
    """
    if not os.path.exists(DATA_FILE):
        return None
    proje_adi = "Proje 1"
    try:
        with open(DATA_FILE, encoding="utf-8") as f:
            d = json.load(f)
        proje_adi = d.get("proje", {}).get("proje_ismi", "Proje 1") or "Proje 1"
    except Exception:
        pass

    proje_dir = yeni_proje(proje_adi)
    # Eski dosyayı yeni konuma kopyala
    shutil.copy2(DATA_FILE, os.path.join(proje_dir, "stok_data.json"))
    if os.path.exists(STOK_EXCEL_FILE):
        shutil.copy2(STOK_EXCEL_FILE, os.path.join(proje_dir, "stok.xlsx"))

    # Eski dosyaları .migrated olarak yeniden adlandır (sil değil — güvenli)
    os.rename(DATA_FILE, DATA_FILE + ".migrated")
    if os.path.exists(STOK_EXCEL_FILE):
        os.rename(STOK_EXCEL_FILE, STOK_EXCEL_FILE + ".migrated")

    _log().info(f"Eski veri taşındı → {proje_dir}")
    return proje_dir
