"""
CutOpt Pro — Lisans Doğrulama Modülü
====================================

RSA imzalı .lic dosyalarını doğrular ve tier (plan) kısıtlamalarını yönetir.

Özellikler:
- Makine kilitli lisans sistemi (Anakart + CPU bazlı ID)
- RSA public key ile offline doğrulama
- Trial / Basic / Professional tier desteği
- Son kullanma tarihi kontrolü

Kullanım:
    from backend.utils.license_manager import LicenseManager

    lm = LicenseManager()
    sonuc = lm.dogrula()

    if sonuc.durum == "GECERSIZ":
        # Aktivasyon dialog göster
    elif sonuc.durum == "TRIAL":
        # Trial kısıtlamaları uygula
    elif sonuc.durum == "GECERLI":
        # Normal çalışma
"""

import os
import sys
import json
import hashlib
import platform
import subprocess
from datetime import datetime
from pathlib import Path
from dataclasses import dataclass
from typing import Optional, Dict, Any


# ─────────────────────────────────────────────
#  PUBLIC KEY (Gömülü — uygulamayla dağıtılır)
# ─────────────────────────────────────────────
PUBLIC_KEY_PEM = """-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAuX8ToxfKiJGHluJwLJHn
zqd/mneLhLSI4U/QOhIwIeLedRkcYzhQPfR0LuEYIaQwFGPKPVd+KPp+tQOS0PVJ
UqDicRhL7r0TE0lHefc6sSCnuHpFQfCQHg5g/1M4Nvn3eWNYigY1eS23Zwnn+lA7
5NWrlzFEid6pS+r74SV65lwA0DdOP1jz0EWtaYYloapa4ZccdLChMBh+dqKVwuvw
CQS+UVps5O0uJt4u+7zZWl/487OYas+s51t8sTfujZROV57Qv/F7Lwz7xDz4bGS5
atpLrivLMXW244+S0H2ccwT90IEuvr4/LBHpzkYrx/i0fEl7HX0CXsKyKXuLERZi
hwIDAQAB
-----END PUBLIC KEY-----"""


from backend.config import LICENSE_FILE

# Trial config dosyası da AppData içinde olmalı
TRIAL_CONFIG_FILE = Path(LICENSE_FILE).parent / ".trial_config"


# ─────────────────────────────────────────────
#  DOĞRULAMA SONUCU
# ─────────────────────────────────────────────
@dataclass
class LicenseResult:
    """Lisans doğrulama sonucu"""
    durum: str  # "GECERLI", "TRIAL", "GECERSIZ", "SURESI_DOLMUS"
    plan: str  # "trial", "basic", "professional"
    ozellikler: Dict[str, Any]
    kalan_gun: int
    mesaj: str
    musteri_adi: Optional[str] = None
    son_kullanma: Optional[str] = None


# ─────────────────────────────────────────────
#  MAKİNE KİMLİĞİ (keygen.py ile aynı)
# ─────────────────────────────────────────────
def get_machine_id() -> str:
    """
    Kararlı donanım bazlı makine kimliği üretir.
    Windows: Anakart seri numarası + C: Sürücü Seri No + CPU
    """
    hw_id = ""
    try:
        if platform.system() == "Windows":
            # 1. Anakart Seri No (En güvenilir)
            try:
                hw_id = subprocess.check_output(
                    'wmic baseboard get serialnumber',
                    shell=True, stderr=subprocess.DEVNULL
                ).decode(errors='ignore').split('\n')[1].strip()
            except Exception:
                hw_id = ""

            # 2. Disk Seri No (Alternatif/Ek)
            if not hw_id or hw_id.lower() in ("to be filled by o.e.m.", "none", "0"):
                try:
                    hw_id = subprocess.check_output(
                        'wmic logicaldisk where deviceid="C:" get volumeserialnumber',
                        shell=True, stderr=subprocess.DEVNULL
                    ).decode(errors='ignore').split('\n')[1].strip()
                except Exception:
                    pass

        # Fallback: Hostname (Eğer her şey başarısız olursa)
        if not hw_id:
            hw_id = platform.node()
    except Exception:
        hw_id = platform.node()

    # CPU bilgisi ekle (Sanal makinelerde bile genellikle sabittir)
    cpu_info = platform.processor() or "unknown_cpu"
    raw = f"{hw_id}{cpu_info}"

    # SHA256 hash'in ilk 16 karakteri
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


# ─────────────────────────────────────────────
#  RSA İMZA DOĞRULAMA
# ─────────────────────────────────────────────
def verify_license_signature(data: dict, signature_b64: str) -> bool:
    """Lisans verisinin RSA imzasını doğrular."""
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding
        from cryptography.hazmat.backends import default_backend
        import base64
    except ImportError:
        return False

    try:
        # Public key yükle
        public_key = serialization.load_pem_public_key(
            PUBLIC_KEY_PEM.encode(),
            backend=default_backend()
        )

        # İmza decode
        signature = base64.b64decode(signature_b64)

        # JSON canonical form (imzalanmış hali)
        message = json.dumps(data, sort_keys=True, ensure_ascii=False).encode('utf-8')

        # Doğrulama
        public_key.verify(
            signature,
            message,
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.MAX_LENGTH
            ),
            hashes.SHA256()
        )
        return True

    except Exception:
        return False


# ─────────────────────────────────────────────
#  TRIAL MODU YÖNETİMİ
# ─────────────────────────────────────────────
class TrialManager:
    """Trial süresi ve hile tespiti yöneticisi."""

    def __init__(self):
        self.config_file = TRIAL_CONFIG_FILE

    def start_trial(self) -> None:
        """Trial süresini başlatır (ilk çalıştırmada)."""
        if self.config_file.exists():
            return  # Zaten başlamış

        config = {
            "baslangic": datetime.now().isoformat(),
            "son_calisma": datetime.now().isoformat(),
            "sure_gun": 15
        }

        with open(self.config_file, "w", encoding="utf-8") as f:
            json.dump(config, f)

    def check_trial(self) -> tuple[bool, int]:
        """
        Trial süresini kontrol eder.

        Returns:
            (gecerli: bool, kalan_gun: int)
        """
        if not self.config_file.exists():
            self.start_trial()

        with open(self.config_file, "r", encoding="utf-8") as f:
            config = json.load(f)

        baslangic = datetime.fromisoformat(config["baslangic"])
        son_calisma = datetime.fromisoformat(config["son_calisma"])
        sure_gun = config["sure_gun"]
        simdi = datetime.now()

        # Hile tespiti: saat geriye alınmış mı?
        if simdi < son_calisma:
            # Sistem saati geri alınmış → trial iptal
            return False, 0

        # Son çalışma zamanını güncelle
        config["son_calisma"] = simdi.isoformat()
        with open(self.config_file, "w", encoding="utf-8") as f:
            json.dump(config, f)

        # Geçen süre
        gecen = (simdi - baslangic).days
        kalan = sure_gun - gecen

        return kalan > 0, max(0, kalan)

    def clear_trial(self) -> None:
        """Trial config'i siler (lisans yüklendiğinde)."""
        if self.config_file.exists():
            self.config_file.unlink()


# ─────────────────────────────────────────────
#  LİSANS MANAGER
# ─────────────────────────────────────────────
class LicenseManager:
    """Lisans doğrulama ve tier yönetimi."""

    def __init__(self, license_path: Optional[Path] = None):
        """
        Args:
            license_path: .lic dosya yolu (None = varsayılan LICENSE_FILE)
        """
        self.license_path = Path(license_path) if license_path else Path(LICENSE_FILE)
        self.trial_manager = TrialManager()

    def dogrula(self) -> LicenseResult:
        """
        Lisans dosyasını doğrular.

        Returns:
            LicenseResult — durum, plan, özellikler, mesaj
        """
        # 1. Lisans dosyası var mı?
        if not self.license_path.exists():
            return self._trial_modu()

        # 2. Dosyayı oku
        try:
            with open(self.license_path, "r", encoding="utf-8") as f:
                lic_data = json.load(f)
        except Exception:
            return LicenseResult(
                durum="GECERSIZ",
                plan="trial",
                ozellikler={},
                kalan_gun=0,
                mesaj="Lisans dosyası okunamadı"
            )

        # 3. İmza doğrula
        imza = lic_data.pop("imza", None)
        if not imza or not verify_license_signature(lic_data, imza):
            return LicenseResult(
                durum="GECERSIZ",
                plan="trial",
                ozellikler=self.get_tier_info("trial"),
                kalan_gun=0,
                mesaj="Lisans imzası geçersiz"
            )

        # 4. Makine ID kontrolü
        makine_id_beklenen = lic_data.get("makine_id", "")
        makine_id_gercek = get_machine_id()

        if makine_id_beklenen != makine_id_gercek:
            return LicenseResult(
                durum="GECERSIZ",
                plan="trial",
                ozellikler=self.get_tier_info("trial"),
                kalan_gun=0,
                mesaj=f"Bu lisans farklı bir bilgisayar içindir.\n"
                      f"Beklenen: {makine_id_beklenen}\n"
                      f"Gerçek: {makine_id_gercek}"
            )

        # 5. Son kullanma tarihi kontrolü
        son_kullanma_str = lic_data.get("son_kullanma", "")
        try:
            son_kullanma = datetime.strptime(son_kullanma_str, "%Y-%m-%d")
            simdi = datetime.now()
            kalan_gun = (son_kullanma - simdi).days

            if kalan_gun < 0:
                return LicenseResult(
                    durum="SURESI_DOLMUS",
                    plan=lic_data.get("plan", "trial"),
                    ozellikler=lic_data.get("ozellikler", {}),
                    kalan_gun=0,
                    mesaj=f"Lisans süresi doldu ({son_kullanma_str})",
                    musteri_adi=lic_data.get("musteri_adi"),
                    son_kullanma=son_kullanma_str
                )
        except Exception:
            kalan_gun = 0

        # 6. Trial config varsa temizle (lisans geçerli)
        self.trial_manager.clear_trial()

        # 7. Başarılı
        return LicenseResult(
            durum="GECERLI",
            plan=lic_data.get("plan", "pro"),
            ozellikler=lic_data.get("ozellikler", self.get_tier_info("pro")),
            kalan_gun=kalan_gun,
            mesaj="Lisans geçerli",
            musteri_adi=lic_data.get("musteri_adi"),
            son_kullanma=son_kullanma_str
        )

    def _trial_modu(self) -> LicenseResult:
        """Trial modunu başlatır ve kontrol eder."""
        gecerli, kalan = self.trial_manager.check_trial()

        if not gecerli:
            return LicenseResult(
                durum="SURESI_DOLMUS",
                plan="trial",
                ozellikler={
                    "max_proje": 5,
                    "max_parca": 100,
                    "excel_export": False,
                    "pdf_export": False,
                    "drive_sync": False,
                    "batch_import": False
                },
                kalan_gun=0,
                mesaj="Trial süresi doldu"
            )

        return LicenseResult(
            durum="TRIAL",
            plan="trial",
            ozellikler=self.get_tier_info("trial"),
            kalan_gun=kalan,
            mesaj=f"Trial modu aktif ({kalan} gün kaldı)"
        )

    def get_tier_info(self, plan: str) -> Dict[str, Any]:
        """
        Plan adına göre tier bilgilerini döner.
        Desteklenen planlar: trial, basic, professional (pro takma ad)
        """
        _professional = {
            "max_proje": -1,
            "max_parca": -1,
            "excel_export": True,
            "pdf_export": True,
            "drive_sync": True,
            "batch_import": True,
            "drag_drop": True
        }
        tiers = {
            "trial": {
                "max_proje": 5,
                "max_parca": 100,
                "excel_export": False,
                "pdf_export": False,
                "drive_sync": False,
                "batch_import": True,   # Butonla import serbest (limitli)
                "drag_drop": False      # Sürükle-bırak Pro'ya özel
            },
            "basic": {
                "max_proje": -1,
                "max_parca": -1,
                "excel_export": True,
                "pdf_export": True,
                "drive_sync": False,
                "batch_import": False,
                "drag_drop": False
            },
            "professional": _professional,
            "pro": _professional,  # geriye dönük takma ad
        }
        return tiers.get(plan, tiers["trial"])

    def yukle_lisans(self, dosya_yolu: str) -> tuple[bool, str]:
        """
        Kullanıcının seçtiği .lic dosyasını ana dizine kopyalar ve doğrular.

        Args:
            dosya_yolu: Kullanıcının seçtiği .lic dosya yolu

        Returns:
            (basarili: bool, mesaj: str)
        """
        try:
            # Geçici doğrulama
            temp_mgr = LicenseManager(Path(dosya_yolu))
            result = temp_mgr.dogrula()

            if result.durum not in ("GECERLI", "TRIAL"):
                return False, result.mesaj

            # Ana dizine kopyala
            import shutil
            shutil.copy2(dosya_yolu, self.license_path)

            # Trial config temizle
            self.trial_manager.clear_trial()

            return True, "Lisans başarıyla yüklendi"

        except Exception as e:
            return False, f"Lisans yüklenirken hata: {e}"
