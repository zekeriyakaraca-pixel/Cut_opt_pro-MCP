"""
Project Management Service

Proje yönetimi iş mantığını içerir.

Sorumluluklar:
- Yeni proje oluşturma
- Proje listeleme
- Proje silme/yeniden adlandırma
- Proje geçişleri
- Legacy data migration

Kullanım:
    service = ProjectService()
    projeler = service.list_all_projects()
    proje_dir = service.create_project("Yeni Proje")
    service.set_active_project(proje_dir)
"""

import json
import logging
import os
import re
import shutil
from typing import Optional, List, Dict, Any

from backend.config import PROJELER_DIR, DATA_FILE, STOK_EXCEL_FILE, APP_CONFIG_FILE
from backend.core.data.models import ProjeData
from backend.utils.file_operations import is_unsafe_path


class ProjectService:
    """
    Proje yönetimi servisi.

    Bu servis:
    - Çoklu proje yapısını yönetir
    - Aktif proje takibi
    - Proje CRUD işlemleri
    - Legacy veri migrasyonu

    Attributes:
        projeler_dir: Projelerin saklandığı ana dizin
        aktif_proje_dir: Aktif proje dizini (global state)
    """

    def __init__(self, projeler_dir: str = PROJELER_DIR):
        """
        Project Service'i başlatır.

        Args:
            projeler_dir: Projelerin saklanacağı dizin
        """
        self.projeler_dir = projeler_dir
        self._aktif_proje_dir: Optional[str] = None

        # Lazy logger
        self._logger: Optional[logging.Logger] = None

    @property
    def logger(self) -> logging.Logger:
        """Lazy logger initialization"""
        if self._logger is None:
            from backend.log import log
            self._logger = log
        return self._logger

    @property
    def aktif_proje_dir(self) -> Optional[str]:
        """Aktif proje dizini"""
        return self._aktif_proje_dir

    def set_active_project(self, proje_dir: Optional[str]) -> None:
        """
        Aktif proje dizinini ayarlar.

        Args:
            proje_dir: Aktif olacak proje dizini (None = aktif proje yok)
        """
        if proje_dir and is_unsafe_path(proje_dir, self.projeler_dir):
            self.logger.error(f"Path traversal engellendi (set_active_project): {proje_dir}")
            return

        self._aktif_proje_dir = proje_dir
        # Global state'i de güncelle (backward compatibility)
        from backend import veri
        veri.set_aktif_proje(proje_dir)
        self.logger.info(f"Aktif proje ayarlandı: {proje_dir}")

    def list_all_projects(self) -> List[Dict[str, Any]]:
        """
        Tüm projeleri listeler.

        Returns:
            List[Dict]: Proje bilgilerinin listesi
                Her eleman: {
                    "klasor_adi": klasör adı,
                    "klasor_yolu": tam yol,
                    "ad": proje görünen adı,
                    "stok_sayisi": stok satır sayısı,
                    "parca_sayisi": parça sayısı
                }

        Example:
            >>> service = ProjectService()
            >>> projeler = service.list_all_projects()
            >>> for p in projeler:
            ...     print(f"{p['ad']} - {p['stok_sayisi']} stok")
        """
        if not os.path.isdir(self.projeler_dir):
            return []

        sonuc = []
        for klasor_adi in sorted(os.listdir(self.projeler_dir)):
            klasor_yolu = os.path.join(self.projeler_dir, klasor_adi)
            if not os.path.isdir(klasor_yolu):
                continue

            veri_dosya = os.path.join(klasor_yolu, "stok_data.json")
            ad = klasor_adi
            stok_sayisi = 0
            parca_sayisi = 0

            if os.path.exists(veri_dosya):
                try:
                    with open(veri_dosya, encoding="utf-8") as f:
                        data = json.load(f)
                    ad = data.get("proje", {}).get("proje_ismi", klasor_adi) or klasor_adi
                    stok_sayisi = len(data.get("stok", []))
                    parca_sayisi = len(data.get("parcalar", []))
                except Exception as e:
                    self.logger.warning(f"Proje verisi okunamadı [{klasor_adi}]: {e}")

            sonuc.append({
                "klasor_adi": klasor_adi,
                "klasor_yolu": klasor_yolu,
                "ad": ad,
                "stok_sayisi": stok_sayisi,
                "parca_sayisi": parca_sayisi,
            })

        return sonuc

    def create_project(self, proje_adi: str) -> str:
        """
        Yeni bir proje oluşturur.

        Args:
            proje_adi: Proje adı (kullanıcı dostu)

        Returns:
            str: Oluşturulan proje dizininin tam yolu

        Example:
            >>> service = ProjectService()
            >>> proje_dir = service.create_project("Fabrika İnşaatı")
            >>> print(proje_dir)
            '/path/to/projeler/Fabrika_Insaati'
        """
        os.makedirs(self.projeler_dir, exist_ok=True)

        # Güvenli klasör adı oluştur
        guvenli_ad = self._safe_folder_name(proje_adi)
        klasor_yolu = os.path.join(self.projeler_dir, guvenli_ad)

        # Benzersiz klasör adı bul
        if os.path.exists(klasor_yolu):
            i = 2
            while os.path.exists(os.path.join(self.projeler_dir, f"{guvenli_ad}_{i}")):
                i += 1
            klasor_yolu = os.path.join(self.projeler_dir, f"{guvenli_ad}_{i}")

        os.makedirs(klasor_yolu)

        # Varsayılan proje verisi oluştur
        proje_data = ProjeData()
        proje_data.proje.proje_ismi = proje_adi

        # Repository kullanarak kaydet
        from backend.core.data.repository import DataRepository
        repo = DataRepository(klasor_yolu)
        repo.save(proje_data)

        self.logger.info(f"Yeni proje oluşturuldu: {proje_adi} → {klasor_yolu}")
        return klasor_yolu

    def delete_project(self, klasor_yolu: str) -> None:
        """
        Projeyi kalıcı olarak siler.

        Args:
            klasor_yolu: Silinecek proje dizini

        Example:
            >>> service = ProjectService()
            >>> service.delete_project("/path/to/projeler/Eski_Proje")
        """
        if is_unsafe_path(klasor_yolu, self.projeler_dir):
            self.logger.error(f"Path traversal engellendi (delete_project): {klasor_yolu}")
            return

        if os.path.isdir(klasor_yolu):
            shutil.rmtree(klasor_yolu)
            self.logger.info(f"Proje silindi: {klasor_yolu}")

    def rename_project(self, eski_klasor: str, yeni_ad: str) -> str:
        """
        Proje adını değiştirir.

        Hem klasör adı hem de proje meta verisi güncellenir.

        Args:
            eski_klasor: Mevcut proje dizini
            yeni_ad: Yeni proje adı

        Returns:
            str: Yeni proje dizin yolu

        Example:
            >>> service = ProjectService()
            >>> yeni_yol = service.rename_project(
            ...     "/path/to/projeler/Eski_Ad",
            ...     "Yeni Proje Adı"
            ... )
        """
        if is_unsafe_path(eski_klasor, self.projeler_dir):
            self.logger.error(f"Path traversal engellendi (rename_project): {eski_klasor}")
            return eski_klasor

        # stok_data.json'daki proje adını güncelle
        veri_dosya = os.path.join(eski_klasor, "stok_data.json")
        if os.path.exists(veri_dosya):
            try:
                with open(veri_dosya, encoding="utf-8") as f:
                    data = json.load(f)

                if "proje" not in data:
                    data["proje"] = {}
                data["proje"]["proje_ismi"] = yeni_ad

                with open(veri_dosya, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
            except Exception as e:
                self.logger.error(f"rename_project — JSON güncelleme hatası: {e}")

        # Klasörü yeniden adlandır
        guvenli_ad = self._safe_folder_name(yeni_ad)
        yeni_klasor = os.path.join(self.projeler_dir, guvenli_ad)

        if yeni_klasor != eski_klasor:
            if os.path.exists(yeni_klasor):
                i = 2
                while os.path.exists(os.path.join(self.projeler_dir, f"{guvenli_ad}_{i}")):
                    i += 1
                yeni_klasor = os.path.join(self.projeler_dir, f"{guvenli_ad}_{i}")
            os.rename(eski_klasor, yeni_klasor)

        self.logger.info(f"Proje yeniden adlandırıldı: {eski_klasor} → {yeni_klasor}")
        return yeni_klasor

    def migrate_legacy_data(self) -> Optional[str]:
        """
        Eski tek-proje yapısını (root stok_data.json) yeni çoklu-proje
        yapısına taşır.

        Returns:
            str: Yeni proje dizini (migration başarılıysa)
            None: Taşınacak veri yok

        Example:
            >>> service = ProjectService()
            >>> proje_dir = service.migrate_legacy_data()
            >>> if proje_dir:
            ...     print(f"Legacy veri taşındı: {proje_dir}")
        """
        if not os.path.exists(DATA_FILE):
            return None

        proje_adi = "Proje 1"
        try:
            with open(DATA_FILE, encoding="utf-8") as f:
                data = json.load(f)
            proje_adi = data.get("proje", {}).get("proje_ismi", "Proje 1") or "Proje 1"
        except Exception:
            pass

        # Yeni proje oluştur
        proje_dir = self.create_project(proje_adi)

        # Eski dosyayı yeni konuma kopyala
        shutil.copy2(DATA_FILE, os.path.join(proje_dir, "stok_data.json"))
        if os.path.exists(STOK_EXCEL_FILE):
            shutil.copy2(STOK_EXCEL_FILE, os.path.join(proje_dir, "stok.xlsx"))

        # Eski dosyaları .migrated olarak yeniden adlandır (güvenli)
        os.rename(DATA_FILE, DATA_FILE + ".migrated")
        if os.path.exists(STOK_EXCEL_FILE):
            os.rename(STOK_EXCEL_FILE, STOK_EXCEL_FILE + ".migrated")

        self.logger.info(f"Eski veri taşındı → {proje_dir}")
        return proje_dir

    def load_app_config(self) -> Dict[str, Any]:
        """
        Uygulama konfigürasyonunu yükler.

        Returns:
            Dict: Konfigürasyon dictionary
                {"aktif_proje": proje_dir, ...}
        """
        if os.path.exists(APP_CONFIG_FILE):
            try:
                with open(APP_CONFIG_FILE, encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    def save_app_config(self, config: Dict[str, Any]) -> None:
        """
        Uygulama konfigürasyonunu kaydeder.

        Args:
            config: Kaydedilecek konfigürasyon dictionary
        """
        try:
            with open(APP_CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self.logger.error(f"save_app_config hatası: {e}")

    def _safe_folder_name(self, ad: str) -> str:
        """
        Proje adını dosya sistemi için güvenli klasör adına çevirir.

        Args:
            ad: Proje adı

        Returns:
            str: Güvenli klasör adı

        Example:
            >>> service = ProjectService()
            >>> service._safe_folder_name("Proje: Fabrika İnşaatı!")
            'Proje_Fabrika_Insaati'
        """
        # Özel karakterleri temizle
        s = re.sub(r'[\\/:*?"<>|]', '_', ad.strip())
        # Boşlukları alt çizgiye çevir
        s = re.sub(r'\s+', '_', s)
        return s or "Proje"
