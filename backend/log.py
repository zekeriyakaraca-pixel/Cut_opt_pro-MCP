"""
log.py — Merkezi loglama modülü
================================
Program boyunca tüm kritik olayları logs/app.log dosyasına yazar.
Kullanım:
    from backend.log import log
    log.info("Stok kaydedildi: 5 kayıt")
    log.warning("Bilinmeyen kalite: ASTM36")
    log.error("JSON okuma hatası", exc_info=True)
"""

import logging
import os
from backend.config import BASE_DIR

LOGS_DIR  = os.path.join(BASE_DIR, "logs")
LOG_FILE  = os.path.join(LOGS_DIR, "app.log")
MAX_BYTES = 2 * 1024 * 1024   # 2 MB — sonrasında rotate
BACKUP_COUNT = 3               # en fazla 3 eski log dosyası

os.makedirs(LOGS_DIR, exist_ok=True)

# ── Handler: dönen log dosyası (RotatingFileHandler)
from logging.handlers import RotatingFileHandler

_handler = RotatingFileHandler(
    LOG_FILE,
    maxBytes=MAX_BYTES,
    backupCount=BACKUP_COUNT,
    encoding="utf-8",
)
_handler.setFormatter(logging.Formatter(
    fmt="%(asctime)s  %(levelname)-8s  %(module)s:%(lineno)d  —  %(message)s",
    datefmt="%d.%m.%Y %H:%M:%S",
))

# ── Konsol handler (sadece WARNING ve üstü — geliştirme için)
_console = logging.StreamHandler()
_console.setLevel(logging.WARNING)
_console.setFormatter(logging.Formatter("%(levelname)s %(module)s — %(message)s"))

log = logging.getLogger("kesim")
# OR-2: Production'da INFO, geliştirmede DEBUG (CUTOPT_DEV=1 ile aktif)
_is_dev = bool(os.environ.get("CUTOPT_DEV"))
log.setLevel(logging.DEBUG if _is_dev else logging.INFO)
log.addHandler(_handler)
log.addHandler(_console)
log.propagate = False

# OR-2: Log dosyasına sadece sahip erişebilsin
try:
    import stat as _stat
    os.chmod(LOG_FILE, _stat.S_IRUSR | _stat.S_IWUSR)
except Exception:
    pass
