"""
backend/export_manager.py — Proje verisi için İhracat ve İthalat (Export/Import) Uzmanı
=======================================================================================
Projeyi JSON (yedek kalitesinde), XML (ERP standartları) ve CSV formunda 
aktarmaya yarayan yardımcı bir servis sağlayıcı.
"""

import os
import json
import csv
from datetime import datetime
import xml.etree.ElementTree as ET
from xml.dom import minidom

from backend.log import log

class ExportManager:
    """Verileri birden farklı formata dökmekten sorumlu sınıf."""

    @staticmethod
    def export_json(data: dict, out_path: str) -> bool:
        """Tüm projenin ham yedeğini (app_data formatı) JSON olarak diske yazar."""
        try:
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            log.info(f"JSON Export başarılı: {out_path}")
            return True
        except Exception as e:
            log.error(f"JSON Export Hatası: {e}")
            return False

    @staticmethod
    def export_csv(data: dict, out_dir: str) -> list[str]:
        """Veriyi 3 farklı CSV dosyasına (Stok, Parcalar, Sonuclar) böler.
        Çıktı olarak oluşturulan dosyaların yollarını döndürür.
        """
        created = []
        try:
            os.makedirs(out_dir, exist_ok=True)
            ts = datetime.now().strftime("%Y%m%d_%H%M")
            base_name = data.get("proje", {}).get("proje_ismi", "proje").replace(" ", "_")

            # 1. Stok CSV
            stok_path = os.path.join(out_dir, f"{base_name}_stok_{ts}.csv")
            with open(stok_path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow(["Cinsi", "Stok Boyu (mm)", "Adet", "Kalite", "Fiyat m", "Notlar"])
                for s in data.get("stok", []):
                    writer.writerow([
                        s.get("cinsi", ""),
                        s.get("stok_boyu", 0),
                        s.get("adet", 0),
                        s.get("kalite", "S235JR"),
                        s.get("fiyat_m", 0.0),
                        s.get("notlar", "")
                    ])
            created.append(stok_path)

            # 2. Parcalar CSV
            parca_path = os.path.join(out_dir, f"{base_name}_parcalar_{ts}.csv")
            with open(parca_path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow(["Poz No", "Cinsi", "Uzunluk (mm)", "Adet", "Kalite"])
                for p in data.get("parcalar", []):
                    writer.writerow([
                        p.get("poz", ""),
                        p.get("cinsi", ""),
                        p.get("uzunluk", 0),
                        p.get("adet", 0),
                        p.get("kalite", "S235JR")
                    ])
            created.append(parca_path)

            log.info(f"CSV Export başarılı. {len(created)} dosya oluşturuldu.")
            return created
        except Exception as e:
            log.error(f"CSV Export Hatası: {e}")
            return created

    @staticmethod
    def export_xml(data: dict, out_path: str) -> bool:
        """Projeyi diğer ticari ERP/MRP programlarının okuyabileceği yapısal XML'e dönüştürür."""
        try:
            root = ET.Element("CutOptProject")
            
            # Proje özellikleri
            proj_info = ET.SubElement(root, "ProjectInfo")
            pdata = data.get("proje", {})
            for k, v in pdata.items():
                child = ET.SubElement(proj_info, k)
                child.text = str(v)
            
            # Stok Listesi
            stok_node = ET.SubElement(root, "StockList")
            for s in data.get("stok", []):
                item = ET.SubElement(stok_node, "StockItem")
                ET.SubElement(item, "Profile").text = str(s.get("cinsi", ""))
                ET.SubElement(item, "Length").text = str(s.get("stok_boyu", 0))
                ET.SubElement(item, "Quantity").text = str(s.get("adet", 0))
                ET.SubElement(item, "Quality").text = str(s.get("kalite", ""))
                ET.SubElement(item, "Price").text = str(s.get("fiyat_m", 0.0))

            # Parça Listesi
            parts_node = ET.SubElement(root, "PartList")
            for p in data.get("parcalar", []):
                item = ET.SubElement(parts_node, "PartItem")
                ET.SubElement(item, "PositionId").text = str(p.get("poz", ""))
                ET.SubElement(item, "Profile").text = str(p.get("cinsi", ""))
                ET.SubElement(item, "Length").text = str(p.get("uzunluk", 0))
                ET.SubElement(item, "Quantity").text = str(p.get("adet", 0))
                ET.SubElement(item, "Quality").text = str(p.get("kalite", ""))

            # Dosyaya güzel formatla yazdır (Pretty Print)
            raw_string = ET.tostring(root, "utf-8")
            reparsed = minidom.parseString(raw_string)
            pretty_xml = reparsed.toprettyxml(indent="  ")

            with open(out_path, "w", encoding="utf-8") as f:
                f.write(pretty_xml)
            
            log.info(f"XML Export başarılı: {out_path}")
            return True
        except Exception as e:
            log.error(f"XML Export Hatası: {e}")
            return False
