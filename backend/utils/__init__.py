"""
Yardımcı fonksiyonlar - Utilities

Exports:
    - qr_generator: QR kod üretimi (qrcode paketi gerektirir)
    - file_operations: Güvenli dosya işlemleri
    - backup_manager: Yedekleme yönetimi
    - excel_handler: Excel import/export
    - profile_cache: Profil DB singleton cache (D2)
"""

from .file_operations import safe_json_write, safe_json_read, ensure_dir
from .backup_manager import BackupManager
from .excel_handler import parse_parca_xlsx, load_stok_from_excel, save_stok_to_excel
from .profile_cache import ProfileCache

# QR kod özelliği opsiyonel - eksik paket varsa uyarı ver
try:
    from .qr_generator import generate_qr_code
    _QR_AVAILABLE = True
except ImportError as e:
    _QR_AVAILABLE = False
    def generate_qr_code(*args, **kwargs):
        """QR kod özelliği kullanılamıyor - qrcode paketi eksik."""
        raise ImportError(
            "QR kod özelliği için 'qrcode' paketi gerekli.\n"
            "Kurmak için: pip install qrcode[pil]"
        ) from e

__all__ = [
    "generate_qr_code",
    "safe_json_write",
    "safe_json_read",
    "ensure_dir",
    "BackupManager",
    "parse_parca_xlsx",
    "load_stok_from_excel",
    "save_stok_to_excel",
]
