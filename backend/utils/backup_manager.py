"""
Backup Management Module

Proje verilerinin güvenli yedeklenmesi ve geri yüklenmesi için
merkezi yönetim modülü.

Özellikler:
- Otomatik yedekleme (açılış, manuel, işlem öncesi)
- Maksimum yedek sayısı limiti (disk yönetimi)
- Yedek meta verisi (tarih, etiket, içerik özeti)
- Güvenli geri yükleme

Kullanım:
    manager = BackupManager(proje_dir)
    backup_name = manager.create_backup("manuel")
    backups = manager.list_backups()
    data = manager.restore_backup(backup_path)
"""

import json
import logging
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from backend.config import MAX_YEDEK


class BackupManager:
    """
    Proje yedekleme ve geri yükleme yöneticisi.

    Bu sınıf:
    - Otomatik yedek oluşturma
    - Yedek meta verisi yönetimi
    - Eski yedekleri temizleme
    - Yedekten geri yükleme

    Attributes:
        proje_dir: Proje klasör yolu
        backup_dir: Yedekler klasör yolu
        max_backups: Maksimum yedek sayısı
    """

    def __init__(
        self,
        proje_dir: str,
        backup_dir: Optional[str] = None,
        max_backups: int = MAX_YEDEK
    ):
        """
        Backup Manager'ı başlatır.

        Args:
            proje_dir: Proje dizini
            backup_dir: Yedek dizini (varsayılan: proje_dir/yedekler)
            max_backups: Maksimum yedek sayısı (eski yedekler silinir)
        """
        self.proje_dir = proje_dir
        self.backup_dir = backup_dir or os.path.join(proje_dir, "yedekler")
        self.max_backups = max_backups

        # Lazy logger
        self._logger: Optional[logging.Logger] = None

    @property
    def logger(self) -> logging.Logger:
        """Lazy logger initialization"""
        if self._logger is None:
            from backend.log import log
            self._logger = log
        return self._logger

    def create_backup(self, etiket: str = "acilis") -> Optional[str]:
        """
        Yeni yedek oluşturur.

        Yedekleme stratejisi:
        1. Veri dosyası var mı kontrol et
        2. Veri gerçekten dolu mu kontrol et (boş veri yedeklenmez)
        3. Zaman damgalı klasör oluştur
        4. stok_data.json + stok.xlsx kopyala
        5. Meta veri yaz
        6. Eski yedekleri temizle

        Args:
            etiket: Yedek etiketi ('acilis', 'manuel', 'temizle_oncesi', vb.)

        Returns:
            str: Yedek klasör adı (başarılı ise)
            None: Yedeklenecek veri yok

        Example:
            >>> manager = BackupManager("/path/to/proje")
            >>> backup_name = manager.create_backup("manuel")
            >>> print(backup_name)
            '20260319_143022_manuel'
        """
        veri_dosya = os.path.join(self.proje_dir, "stok_data.json")
        stok_excel = os.path.join(self.proje_dir, "stok.xlsx")

        # Veri dosyası yoksa yedek alma
        if not os.path.exists(veri_dosya):
            return None

        # Verinin gerçekten dolu olup olmadığını kontrol et
        try:
            with open(veri_dosya, encoding="utf-8") as f:
                data = json.load(f)
            if not data.get("stok") and not data.get("parcalar"):
                return None  # Boş veri, yedeklemeye gerek yok
        except Exception as e:
            self.logger.error(f"create_backup hatası: {e}")
            return None

        # Yedek klasörü oluştur
        os.makedirs(self.backup_dir, exist_ok=True)

        # Zaman damgalı klasör adı
        zaman = datetime.now().strftime("%Y%m%d_%H%M%S")
        klasor_adi = f"{zaman}_{etiket}"
        klasor_yolu = os.path.join(self.backup_dir, klasor_adi)
        os.makedirs(klasor_yolu, exist_ok=True)

        # stok_data.json'u kopyala
        shutil.copy2(veri_dosya, os.path.join(klasor_yolu, "stok_data.json"))

        # stok.xlsx varsa onu da kopyala
        if os.path.exists(stok_excel):
            shutil.copy2(stok_excel, os.path.join(klasor_yolu, "stok.xlsx"))

        # Yedek meta verisi oluştur
        meta = {
            "tarih": datetime.now().strftime("%d.%m.%Y %H:%M:%S"),
            "etiket": etiket,
            "stok_sayisi": len(data.get("stok", [])),
            "parca_sayisi": len(data.get("parcalar", [])),
            "proje_ismi": data.get("proje", {}).get("proje_ismi", ""),
        }
        with open(os.path.join(klasor_yolu, "meta.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)

        # Eski yedekleri temizle
        self._cleanup_old_backups()

        self.logger.info(f"Yedek oluşturuldu: {klasor_adi}")
        return klasor_adi

    def list_backups(self) -> List[Dict[str, Any]]:
        """
        Mevcut yedekleri listeler (yeniden eskiye sıralı).

        Returns:
            List[Dict]: Yedek bilgisi dictionarylerinin listesi
                Her eleman: {
                    "klasor": klasör adı,
                    "klasor_yolu": tam yol,
                    "tarih": tarih string,
                    "etiket": yedek etiketi,
                    "stok_sayisi": stok sayısı,
                    "parca_sayisi": parça sayısı,
                    "proje_ismi": proje adı
                }

        Example:
            >>> manager = BackupManager("/path/to/proje")
            >>> backups = manager.list_backups()
            >>> for b in backups:
            ...     print(f"{b['tarih']} - {b['etiket']} ({b['stok_sayisi']} stok)")
        """
        if not os.path.isdir(self.backup_dir):
            return []

        sonuc = []
        for klasor_adi in sorted(os.listdir(self.backup_dir), reverse=True):
            klasor_yolu = os.path.join(self.backup_dir, klasor_adi)
            if not os.path.isdir(klasor_yolu):
                continue

            # Meta verisini oku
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
                "klasor": klasor_adi,
                "klasor_yolu": klasor_yolu,
                "tarih": meta.get("tarih", klasor_adi[:15]),
                "etiket": meta.get("etiket", "-"),
                "stok_sayisi": meta.get("stok_sayisi", "-"),
                "parca_sayisi": meta.get("parca_sayisi", "-"),
                "proje_ismi": meta.get("proje_ismi", "-"),
            })

        return sonuc

    def restore_backup(self, klasor_yolu: str) -> Dict[str, Any]:
        """
        Yedekten veri yükler (DİKKAT: kaydetmez, sadece okur).

        Çağıran kod bu veriyi kaydetmekten sorumludur.

        Args:
            klasor_yolu: Yedek klasörünün tam yolu

        Returns:
            Dict: Yüklenen veri dictionary

        Raises:
            FileNotFoundError: Yedek dosya bulunamadı
            RuntimeError: Dosya bozuk veya okunamıyor

        Example:
            >>> manager = BackupManager("/path/to/proje")
            >>> backups = manager.list_backups()
            >>> data = manager.restore_backup(backups[0]['klasor_yolu'])
            >>> # data dict'i şimdi kullanılabilir (repository.save() ile kaydedilebilir)
        """
        veri_dosya = os.path.join(klasor_yolu, "stok_data.json")

        if not os.path.exists(veri_dosya):
            raise FileNotFoundError(
                f"Yedekte stok_data.json bulunamadı: {klasor_yolu}"
            )

        try:
            with open(veri_dosya, encoding="utf-8") as f:
                data = json.load(f)

            # Veriyi doldur (eksik alanlar için)
            data = self._fill_data(data)

            self.logger.info(f"Yedekten veri yüklendi: {klasor_yolu}")
            return data

        except json.JSONDecodeError as e:
            self.logger.error(f"restore_backup — JSON bozuk [{klasor_yolu}]: {e}")
            raise RuntimeError(f"Yedek dosyası bozuk (JSON hatası): {e}") from e
        except OSError as e:
            self.logger.error(f"restore_backup — dosya okunamadı [{klasor_yolu}]: {e}")
            raise RuntimeError(f"Yedek dosyası okunamadı: {e}") from e

    def delete_backup(self, klasor_yolu: str) -> None:
        """
        Belirli bir yedeği siler.

        Args:
            klasor_yolu: Silinecek yedek klasörünün tam yolu

        Example:
            >>> manager = BackupManager("/path/to/proje")
            >>> backups = manager.list_backups()
            >>> manager.delete_backup(backups[-1]['klasor_yolu'])  # En eski yedeği sil
        """
        if os.path.isdir(klasor_yolu):
            try:
                shutil.rmtree(klasor_yolu)
                self.logger.info(f"Yedek silindi: {klasor_yolu}")
            except Exception as e:
                self.logger.error(f"Yedek silinemedi [{klasor_yolu}]: {e}")
                raise

    def _cleanup_old_backups(self) -> None:
        """
        Maksimum yedek sayısını aşan eski yedekleri siler.

        Bu fonksiyon her yedekleme sonrası otomatik çağrılır.
        """
        if not os.path.isdir(self.backup_dir):
            return

        klasorler = sorted([
            d for d in os.listdir(self.backup_dir)
            if os.path.isdir(os.path.join(self.backup_dir, d))
        ])

        # Fazlası varsa en eskileri sil
        fazla = len(klasorler) - self.max_backups
        if fazla > 0:
            for klasor in klasorler[:fazla]:
                try:
                    shutil.rmtree(os.path.join(self.backup_dir, klasor))
                    self.logger.debug(f"Eski yedek temizlendi: {klasor}")
                except Exception as e:
                    self.logger.warning(f"Eski yedek silinemedi [{klasor}]: {e}")

    def _fill_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Eksik anahtarları varsayılan değerlerle doldurur.

        Args:
            data: Veri dictionary

        Returns:
            Dict: Doldurulmuş veri
        """
        try:
            if not isinstance(data, dict):
                self.logger.warning("_fill_data: veri dict değil, varsayılan döndü")
                return self._default_data()

            if "stok" not in data:
                data["stok"] = []
            if "parcalar" not in data:
                data["parcalar"] = []
            if "ayarlar" not in data:
                data["ayarlar"] = {"fire_payi": 3}
            if not isinstance(data["ayarlar"], dict):
                data["ayarlar"] = {"fire_payi": 3}
            if "fire_payi" not in data["ayarlar"]:
                data["ayarlar"]["fire_payi"] = 3
            if "proje" not in data:
                data["proje"] = {
                    "proje_ismi": "Proje 1",
                    "firma_ismi": "",
                    "yuklenici_firma": "",
                    "hazirlayan": ""
                }
            return data
        except Exception as e:
            self.logger.error(f"_fill_data hatası: {e}")
            return self._default_data()

    def _default_data(self) -> Dict[str, Any]:
        """Varsayılan boş veri yapısı döner"""
        return {
            "stok": [],
            "parcalar": [],
            "ayarlar": {"fire_payi": 3},
            "proje": {
                "proje_ismi": "Proje 1",
                "firma_ismi": "",
                "yuklenici_firma": "",
                "hazirlayan": ""
            },
        }

    def get_backup_size(self, klasor_yolu: str) -> int:
        """
        Yedek klasörünün toplam boyutunu byte cinsinden döner.

        Args:
            klasor_yolu: Yedek klasör yolu

        Returns:
            int: Toplam boyut (bytes)
        """
        total_size = 0
        for dirpath, dirnames, filenames in os.walk(klasor_yolu):
            for filename in filenames:
                filepath = os.path.join(dirpath, filename)
                if os.path.exists(filepath):
                    total_size += os.path.getsize(filepath)
        return total_size
