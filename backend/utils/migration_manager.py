import os
import shutil
import logging
from backend.config import (
    LEGACY_DATA_FILE, LEGACY_STOK_EXCEL_FILE, LEGACY_PROJELER_DIR, LEGACY_LICENSE_FILE, LEGACY_PROFIL_DB_FILE,
    DATA_FILE, STOK_EXCEL_FILE, PROJELER_DIR, LICENSE_FILE, PROFIL_DB_FILE, USER_DATA_DIR
)

log = logging.getLogger("migration")

def check_and_migrate():
    """
    Eski konumdaki (Program Files / EXE dizini) verileri AppData'ya taşır.
    Sadece bir kez (ilk açılışta) çalışır.
    """
    # Taşıma listesi (Eski Yol, Yeni Yol)
    transfer_items = [
        (LEGACY_DATA_FILE, DATA_FILE),
        (LEGACY_STOK_EXCEL_FILE, STOK_EXCEL_FILE),
        (LEGACY_LICENSE_FILE, LICENSE_FILE),
        (LEGACY_PROFIL_DB_FILE, PROFIL_DB_FILE),
    ]

    migrated_count = 0

    # 1. Tekil dosyaları taşı
    for src, dst in transfer_items:
        if os.path.exists(src) and not os.path.exists(dst):
            try:
                # Yeni klasör yollarını oluştur
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                
                # Kopyala (shutil.copy2 metadata'yı korur)
                shutil.copy2(src, dst)
                log.info(f"Migration: {src} -> {dst} taşındı.")
                
                # Eski dosyayı silme, ismini değiştir (GÜVENLİ)
                os.rename(src, src + ".migrated_backup")
                migrated_count += 1
            except Exception as e:
                log.error(f"Migration hatası ({src}): {e}")

    # 2. Projeler klasörünü taşı
    if os.path.exists(LEGACY_PROJELER_DIR) and os.path.isdir(LEGACY_PROJELER_DIR):
        # 'projeler' klasörü hedefte yoksa veya boşsa taşı
        if not os.path.exists(PROJELER_DIR) or not os.listdir(PROJELER_DIR):
            try:
                os.makedirs(os.path.dirname(PROJELER_DIR), exist_ok=True)
                # İçindeki her bir proje klasörünü tek tek taşı (daha kontrollü)
                for item in os.listdir(LEGACY_PROJELER_DIR):
                    src_p = os.path.join(LEGACY_PROJELER_DIR, item)
                    dst_p = os.path.join(PROJELER_DIR, item)
                    if os.path.isdir(src_p):
                        if not os.path.exists(dst_p):
                            shutil.copytree(src_p, dst_p)
                            log.info(f"Migration Proje: {item} taşındı.")
                
                # Eski dizini işaretle
                os.rename(LEGACY_PROJELER_DIR, LEGACY_PROJELER_DIR + ".migrated_backup")
                migrated_count += 1
            except Exception as e:
                log.error(f"Migration Projeler hatası: {e}")

    return migrated_count > 0
