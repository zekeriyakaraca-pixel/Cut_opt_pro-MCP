"""
backend/drive_sync.py — Google Drive Bulut Yedekleme
=====================================================
Son kullanıcı için kurulum gerektirmez:
  - credentials.json uygulamanın içine paketlenmiştir
  - İlk çalıştırmada tarayıcıda Google hesabı seçilir
  - Token %LOCALAPPDATA%\\CutOptPro\\token.json'a kaydedilir,
    bir daha sorulmaz
  - Bağlantı istendiğinde 'Drive Bağlantısı' diyaloğundan kesilebilir

Dışarıya açık API:
  is_authenticated() -> bool
  authenticate()     -> (bool, str)   ← QThread içinden çağrılmalı
  revoke()
  upload_backup(zip_path) -> (bool, str)
"""

import os
import sys
import pathlib
from backend.log import log
from backend.config import BASE_DIR

# ── Yol yardımcıları ────────────────────────────────────────────────────────

def _resource_path(rel: str) -> str:
    """PyInstaller EXE veya normal Python ortamında kaynak dosya yolu."""
    try:
        base = sys._MEIPASS          # PyInstaller geçici klasörü
    except AttributeError:
        base = str(BASE_DIR)         # Kaynak kod: proje kök dizini
    return os.path.join(base, rel)


def _appdata_dir() -> str:
    """Kullanıcıya özel, yazılabilir veri dizini (Windows AppData)."""
    root = os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
    path = os.path.join(root, "CutOptPro")
    pathlib.Path(path).mkdir(parents=True, exist_ok=True)
    return path


def _token_path() -> str:
    return os.path.join(_appdata_dir(), "token.json")


def _cred_path() -> str:
    return os.path.join(_appdata_dir(), "credentials.json")


# ── Google API kontrolü ─────────────────────────────────────────────────────

try:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    _API_OK = True
except ImportError:
    _API_OK = False

SCOPES = ["https://www.googleapis.com/auth/drive.file"]

_MISSING_API_MSG = (
    "Google Drive servisleri bu sürümde düzgün yapılandırılmamış.\n"
    "Lütfen programın en güncel sürümünü kullandığınızdan emin olun\n"
    "veya teknik destek ekibiyle iletişime geçin."
)

# ── credentials.json deploy ─────────────────────────────────────────────────

def _deploy_credentials() -> bool:
    """Paketli credentials.json'ı AppData'ya bir kez kopyalar."""
    dest = _cred_path()
    if os.path.exists(dest):
        return True
    src = _resource_path("credentials.json")
    if not os.path.exists(src):
        log.error(f"Drive: credentials.json bulunamadı: {src}")
        return False
    try:
        import shutil
        shutil.copy2(src, dest)
        log.info(f"Drive: credentials.json kopyalandı → {dest}")
        return True
    except Exception as e:
        log.error(f"Drive: credentials.json kopyalanamadı: {e}")
        return False


# ── İç yardımcılar ──────────────────────────────────────────────────────────

def _save_token(creds) -> None:
    tp = _token_path()
    try:
        with open(tp, "w", encoding="utf-8") as f:
            f.write(creds.to_json())
        import stat
        os.chmod(tp, stat.S_IRUSR | stat.S_IWUSR)   # Sadece sahibi okuyabilir
    except Exception as e:
        log.error(f"Drive: Token kaydedilemedi: {e}")


def _load_valid_creds():
    """
    Kaydedilmiş token'ı yükler; süresi dolmuşsa otomatik yeniler.
    Geçerli Credentials döndürür veya None.
    Tarayıcı açmaz.
    """
    tp = _token_path()
    if not os.path.exists(tp):
        return None
    try:
        creds = Credentials.from_authorized_user_file(tp, SCOPES)
        if creds.valid:
            return creds
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            if creds.valid:
                _save_token(creds)
                return creds
    except Exception as e:
        log.warning(f"Drive: Token geçersiz, yeniden giriş gerekiyor: {e}")
    return None


# ── Dışarıya açık API ───────────────────────────────────────────────────────

def is_authenticated() -> bool:
    """
    Token dosyası var ve geçerli mi?
    Hızlı kontrol — tarayıcı açmaz, servis kurmaz.
    """
    if not _API_OK:
        return False
    return _load_valid_creds() is not None


def authenticate() -> tuple[bool, str]:
    """
    Google OAuth akışını tamamlar.
    Tarayıcı açılır; kullanıcı hesabını seçip izin verir.
    Token AppData'ya kaydedilir, bir daha sorulmaz.

    UYARI: Bu fonksiyon bloklayıcıdır (tarayıcı akışı biter bitmez döner).
           Bir QThread içinden çağrılmalıdır, ana UI thread'inden değil.

    Döndürür: (başarılı, hata_mesajı)
    """
    if not _API_OK:
        return False, _MISSING_API_MSG

    if not _deploy_credentials():
        return False, (
            f"credentials.json bulunamadı.\n"
            f"Beklenen konum: {_cred_path()}"
        )

    try:
        # Önce mevcut token'ı dene (yeniden giriş gerekmesin)
        creds = _load_valid_creds()

        if not creds:
            # Token yoksa veya yenilenemiyorsa tarayıcı akışı başlat
            flow = InstalledAppFlow.from_client_secrets_file(_cred_path(), SCOPES)
            creds = flow.run_local_server(port=0)

        _save_token(creds)
        log.info("Drive: Kimlik doğrulama başarılı.")
        return True, ""

    except Exception as e:
        log.error(f"Drive: Kimlik doğrulama hatası: {e}")
        return False, str(e)


def revoke() -> None:
    """Token'ı silerek Google Drive bağlantısını keser."""
    tp = _token_path()
    try:
        if os.path.exists(tp):
            os.remove(tp)
            log.info("Drive: Bağlantı kesildi (token silindi).")
    except Exception as e:
        log.error(f"Drive: Token silinemedi: {e}")


def upload_backup(zip_path: str) -> tuple[bool, str]:
    """
    Belirtilen zip dosyasını Google Drive'a yükler.
    Döndürür: (başarılı, hata_mesajı)
    """
    if not _API_OK:
        return False, _MISSING_API_MSG

    if not os.path.exists(zip_path):
        return False, f"Dosya bulunamadı: {zip_path}"

    creds = _load_valid_creds()
    if not creds:
        return False, (
            "Google Drive bağlantısı kurulmamış.\n"
            "Lütfen önce 'Drive Bağlantısı' üzerinden Google hesabınızla giriş yapın."
        )

    try:
        service = build("drive", "v3", credentials=creds)
        file_metadata = {
            "name": os.path.basename(zip_path),
            "mimeType": "application/zip",
        }
        media = MediaFileUpload(zip_path, mimetype="application/zip", resumable=True)
        result = service.files().create(
            body=file_metadata,
            media_body=media,
            fields="id"
        ).execute()
        fid = result.get("id", "?")
        log.info(f"Drive: Yüklendi → {os.path.basename(zip_path)} (id={fid})")
        return True, ""

    except Exception as e:
        log.error(f"Drive: Yükleme hatası: {e}")
        return False, str(e)
