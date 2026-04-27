"""
backend/template_manager.py — Proje Şablon (Template) Yöneticisi
================================================================
Kullanıcıların mevcut projelerini (örneğin sık kullanılan stok veya profil listesi), 
daha sonra diğer projelerde 'base' (temel) olarak kopyalayabilmesi için
şablon kütüphanesi oluşturur ve oradan yeni proje türetir.
"""

import os
import shutil
from typing import List, Optional

from backend.config import BASE_DIR
from backend.log import log
from backend.utils.file_operations import ensure_dir, is_unsafe_path

TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
ensure_dir(TEMPLATES_DIR)

class TemplateManager:
    """Proje klasörlerini şablon niyetine kopyalamaya ve yönetmeye yarar."""

    @staticmethod
    def list_templates() -> List[dict]:
        """Sistemde kayıtlı şablonları listeler."""
        templates = []
        if not os.path.exists(TEMPLATES_DIR):
            return templates
            
        for d in os.listdir(TEMPLATES_DIR):
            t_path = os.path.join(TEMPLATES_DIR, d)
            if os.path.isdir(t_path):
                # Data.json vs var mı basit kontrol
                json_p = os.path.join(t_path, "data.json")
                valid = os.path.exists(json_p)
                templates.append({
                    "ad": d,
                    "yol": t_path,
                    "gecerli": valid,
                    "boyut": sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(t_path) for f in fs)
                })
        return sorted(templates, key=lambda x: x["ad"].lower())

    @staticmethod
    def save_as_template(proje_dir: str, template_adi: str) -> bool:
        """Belirtilen proje_dir klasörünü, templates/ altına template_adi ile kopyalar."""
        if not os.path.isdir(proje_dir):
            log.error(f"Şablon yapılacak klasör bulunamadı: {proje_dir}")
            return False
            
        temiz_ad = template_adi.replace("/", "_").replace("\\", "_").strip()
        hedef_dir = os.path.join(TEMPLATES_DIR, temiz_ad)

        if is_unsafe_path(hedef_dir, TEMPLATES_DIR):
            log.error(f"Path traversal engellendi (save_as_template): {hedef_dir}")
            return False
        
        try:
            if os.path.exists(hedef_dir):
                log.warning(f"Şablon '{temiz_ad}' mevcut. Üzerine yazılıyor...")
                shutil.rmtree(hedef_dir)
            
            # Shutil ile her şeyi kopyala
            shutil.copytree(proje_dir, hedef_dir)
            
            # Kurtarma (recovery) veya log dosyalarını temizle (sadece saf veri kalsın)
            for f in os.listdir(hedef_dir):
                if f.endswith(".recovery") or "yedek" in f.lower():
                    try:
                        f_path = os.path.join(hedef_dir, f)
                        if os.path.isfile(f_path): os.remove(f_path)
                        elif os.path.isdir(f_path): shutil.rmtree(f_path)
                    except:
                        pass
            
            log.info(f"Şablon kaydedildi: {hedef_dir}")
            return True
        except Exception as e:
            log.error(f"Şablon kaydetme hatası: {e}")
            return False

    @staticmethod
    def create_project_from_template(template_adi: str, yeni_proje_adi: str) -> Optional[str]:
        """Seçilen şablon klasöründen yepyeni bir proje oluşturur ve yolunu döner."""
        from backend.veri import _projeler_dir  # Circular import yapmamak için içeride import
        
        kaynak_dir = os.path.join(TEMPLATES_DIR, template_adi)
        if is_unsafe_path(kaynak_dir, TEMPLATES_DIR):
            log.error(f"Path traversal engellendi (create_project_from_template kaynak): {kaynak_dir}")
            return None
        
        if not os.path.isdir(kaynak_dir):
            log.error(f"Şablon bulunamadı: {template_adi}")
            return None
            
        temiz_ad = yeni_proje_adi.replace("/", "_").replace("\\", "_").strip()
        projeler_klasoru = _projeler_dir()
        hedef_dir = os.path.join(projeler_klasoru, temiz_ad)
        
        if is_unsafe_path(hedef_dir, projeler_klasoru):
            log.error(f"Path traversal engellendi (create_project_from_template hedef): {hedef_dir}")
            return None

        # Eğer hedef proje zaten varsa 1, 2 ekle
        idx = 1
        asıl_hedef = hedef_dir
        while os.path.exists(asıl_hedef):
            asıl_hedef = f"{hedef_dir}_{idx}"
            idx += 1
            
        try:
            shutil.copytree(kaynak_dir, asıl_hedef)
            log.info(f"Şablondan yeni proje üretildi: {asıl_hedef}")
            return asıl_hedef
        except Exception as e:
            log.error(f"Şablondan proje yaratma hatası: {e}")
            return None

    @staticmethod
    def delete_template(template_adi: str) -> bool:
        """Şablonu siler."""
        t_path = os.path.join(TEMPLATES_DIR, template_adi)

        if is_unsafe_path(t_path, TEMPLATES_DIR):
            log.error(f"Path traversal engellendi (delete_template): {t_path}")
            return False

        if os.path.isdir(t_path):
            try:
                shutil.rmtree(t_path)
                log.info(f"Şablon silindi: {template_adi}")
                return True
            except Exception as e:
                log.error(f"Şablon silinirken hata: {e}")
        return False
