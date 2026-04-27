"""
Dosya İşlemleri Yardımcıları - CutOpt Pro
==========================================

Güvenli dosya okuma/yazma işlemleri.
Atomik yazma (temp→rename) ile veri bütünlüğü garantisi.

Kullanım:
    from backend.utils.file_operations import safe_json_write, safe_json_read

    # JSON kaydet
    data = {"stok": [], "parcalar": []}
    safe_json_write("data.json", data)

    # JSON oku
    data = safe_json_read("data.json", default={})

Özellikler:
    - Atomik yazma (yarım dosya yazma riski yok)
    - Otomatik dizin oluşturma
    - Hata yönetimi
    - Backup desteği
"""

import json
import os
import shutil
import tempfile
from typing import Any, Dict, Optional
from pathlib import Path


def safe_json_write(
    file_path: str,
    data: Dict[str, Any],
    *,
    indent: int = 2,
    ensure_ascii: bool = False
) -> None:
    """
    JSON verisini atomik olarak yazar (temp→rename stratejisi).

    Atomik yazma sayesinde:
    - Yazma sırasında çökme olsa bile eski dosya zarar görmez
    - Yarım JSON dosyası yazılmaz (corrupt data riski yok)

    Args:
        file_path: Hedef dosya yolu (mutlak yol önerilir)
        data: Yazılacak JSON dict
        indent: JSON girintileme (okunabilirlik için)
        ensure_ascii: False ise Türkçe karakterler korunur

    Raises:
        OSError: Dosya yazılamazsa
        TypeError: data JSON-serializable değilse

    Examples:
        >>> import tempfile
        >>> import os
        >>> tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".json")
        >>> safe_json_write(tmp.name, {"test": "veri"})
        >>> os.path.exists(tmp.name)
        True
        >>> os.unlink(tmp.name)  # Cleanup
    """
    # Dizin kontrolü
    dirpath = os.path.dirname(file_path)
    if dirpath:  # Eğer path'de dizin varsa
        os.makedirs(dirpath, exist_ok=True)

    # Temp dosya aynı disk bölümünde olmalı (atomik rename için)
    # mkstemp güvenli unique dosya oluşturur
    fd, tmp_path = tempfile.mkstemp(
        dir=dirpath or ".",
        suffix=".tmp",
        prefix=".cutopt_"
    )

    try:
        # Dosya descriptor ile yaz
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=ensure_ascii, indent=indent)

        # Atomik rename (POSIX'te atomik, Windows'ta quasi-atomic)
        # os.replace() Python 3.3+ ile atomik rename
        os.replace(tmp_path, file_path)

    except Exception:
        # Hata durumunda temp dosyayı temizle
        try:
            os.unlink(tmp_path)
        except Exception:
            pass  # İgnore cleanup errors
        raise


def safe_json_read(
    file_path: str,
    *,
    default: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    JSON dosyasını güvenli şekilde okur.

    Args:
        file_path: Okunacak dosya yolu
        default: Dosya yoksa/bozuksa dönecek değer

    Returns:
        JSON dict veya default

    Examples:
        >>> # Var olmayan dosya
        >>> data = safe_json_read("nonexistent.json", default={"empty": True})
        >>> data
        {'empty': True}
    """
    if default is None:
        default = {}

    # Dosya yoksa default dön
    if not os.path.exists(file_path):
        return default

    try:
        with open(file_path, encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        # Corrupt/unreadable dosya → default dön
        return default


def ensure_dir(path: str) -> None:
    """
    Dizini oluşturur (yoksa). Var olan dizine dokunmaz.

    Args:
        path: Oluşturulacak dizin yolu

    Examples:
        >>> import tempfile
        >>> import os
        >>> tmp_dir = tempfile.mkdtemp()
        >>> new_dir = os.path.join(tmp_dir, "test", "nested")
        >>> ensure_dir(new_dir)
        >>> os.path.isdir(new_dir)
        True
        >>> import shutil
        >>> shutil.rmtree(tmp_dir)  # Cleanup
    """
    os.makedirs(path, exist_ok=True)


def backup_file(
    source_path: str,
    backup_dir: str,
    *,
    max_backups: int = 10,
    keep_extension: bool = True
) -> Optional[str]:
    """
    Dosyayı backup dizinine kopyalar.

    Args:
        source_path: Kaynak dosya
        backup_dir: Backup dizini
        max_backups: Maksimum backup sayısı (eski olanlar silinir)
        keep_extension: True ise dosya uzantısını koru

    Returns:
        Backup dosya yolu (başarılı) veya None (kaynak dosya yok)

    Examples:
        >>> import tempfile, os
        >>> # Kaynak dosya oluştur
        >>> tmp_src = tempfile.NamedTemporaryFile(delete=False, suffix=".json")
        >>> tmp_src.write(b'{"test": true}')
        16
        >>> tmp_src.close()
        >>> # Backup dizini
        >>> tmp_backup_dir = tempfile.mkdtemp()
        >>> # Backup al
        >>> backup_path = backup_file(tmp_src.name, tmp_backup_dir)
        >>> backup_path is not None
        True
        >>> os.path.exists(backup_path)
        True
        >>> # Cleanup
        >>> os.unlink(tmp_src.name)
        >>> import shutil
        >>> shutil.rmtree(tmp_backup_dir)
    """
    if not os.path.exists(source_path):
        return None

    ensure_dir(backup_dir)

    # Backup dosya adı: original_name.TIMESTAMP.ext
    import time
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    base_name = os.path.basename(source_path)

    if keep_extension:
        name, ext = os.path.splitext(base_name)
        backup_name = f"{name}.{timestamp}{ext}"
    else:
        backup_name = f"{base_name}.{timestamp}"

    backup_path = os.path.join(backup_dir, backup_name)

    # Kopyala
    shutil.copy2(source_path, backup_path)

    # Eski backupları temizle
    _cleanup_old_backups(backup_dir, max_backups)

    return backup_path


def _cleanup_old_backups(backup_dir: str, max_backups: int) -> None:
    """
    Eski backup dosyalarını siler (en yenileri tutar).

    Args:
        backup_dir: Backup dizini
        max_backups: Tutulacak maksimum dosya sayısı
    """
    if not os.path.isdir(backup_dir):
        return

    # Tüm dosyaları listele, modifikasyon zamanına göre sırala
    files = []
    for f in os.listdir(backup_dir):
        fpath = os.path.join(backup_dir, f)
        if os.path.isfile(fpath):
            files.append((os.path.getmtime(fpath), fpath))

    # Yeniden eskiye sırala
    files.sort(reverse=True)

    # max_backups'tan fazlasını sil
    for _, fpath in files[max_backups:]:
        try:
            os.unlink(fpath)
        except Exception:
            pass  # Ignore deletion errors


def file_exists_and_readable(file_path: str) -> bool:
    """
    Dosya var mı ve okunabilir mi?

    Args:
        file_path: Kontrol edilecek dosya

    Returns:
        True ise dosya mevcut ve okunabilir

    Examples:
        >>> file_exists_and_readable(__file__)  # Bu dosyanın kendisi
        True
        >>> file_exists_and_readable("nonexistent_file_xyz.txt")
        False
    """
    return os.path.isfile(file_path) and os.access(file_path, os.R_OK)


def get_file_size_mb(file_path: str) -> float:
    """
    Dosya boyutunu MB cinsinden döner.

    Args:
        file_path: Dosya yolu

    Returns:
        Boyut (MB) veya 0.0 (dosya yoksa)

    Examples:
        >>> size = get_file_size_mb(__file__)
        >>> size > 0
        True
    """
    if not os.path.exists(file_path):
        return 0.0

    size_bytes = os.path.getsize(file_path)
    return size_bytes / (1024 * 1024)


def is_unsafe_path(path: str, base_dir: str) -> bool:
    """
    Path traversal girişimlerini kontrol eder. Bir yolun, olması
    gereken temel dizinin dışına çıkıp çıkmadığını doğrular.

    Args:
        path: Kontrol edilecek yol.
        base_dir: Yolun içinde kalması gereken temel dizin.

    Returns:
        Yol, temel dizinin dışındaysa True, aksi takdirde False.
    """
    try:
        # İki yolu da mutlak ve normalize (../, ./ gibi ifadelerden arınmış) hale getir
        abs_path = os.path.realpath(path)
        abs_base = os.path.realpath(base_dir)
        return not abs_path.startswith(abs_base)
    except Exception:
        # Geçersiz yollar (örn. Windows'ta geçersiz karakterler) güvensiz kabul edilir
        return True
