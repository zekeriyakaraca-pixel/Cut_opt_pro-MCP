import os
import sys
from typing import List, Dict, Any, Optional

# Proje kök dizinini path'e ekle
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.veri import (
    load_data, save_data, proje_listesi, set_aktif_proje,
    yeni_proje, load_app_config
)
from backend.algoritma import optimize_kesim, kesim_raporu_profil
from backend.excel_io import parse_xlsx, excel_export
from backend.pdf_export import (
    pdf_kesim_karti_olustur, pdf_malzeme_listesi_olustur,
    pdf_gorsel_kesim_plani
)

class AgentBridge:
    """
    CutOpt Pro fonksiyonlarını UI (Arayüz) olmadan çağıran köprü sınıfı.
    """
    def __init__(self):
        self.config = load_app_config()
        # config['aktif_proje'] klasör yolunu tutar
        self.active_project_path = self.config.get("aktif_proje")
        
        if not self.active_project_path:
            proyeler = self.list_projects()
            if proyeler:
                self.active_project_path = proyeler[0]["klasor_yolu"]
        
        if self.active_project_path:
            set_aktif_proje(self.active_project_path)
            self.data = load_data()
        else:
            self.data = {"parcalar": [], "stok": [], "proje": {}}
        
        self.last_results = {} # Son optimizasyon sonuçlarını tutar

    def list_projects(self) -> List[Dict[str, Any]]:
        """Mevcut projeleri detaylı listeler."""
        return proje_listesi()

    def select_project(self, name: str) -> bool:
        """Proje adına göre projeyi değiştirir."""
        for p in self.list_projects():
            if p["ad"] == name or p["klasor_adi"] == name:
                self.active_project_path = p["klasor_yolu"]
                set_aktif_proje(self.active_project_path)
                self.data = load_data()
                return True
        return False

    def import_excel(self, file_path: str, sheet_name: Optional[str] = None) -> Dict[str, Any]:
        """Excel dosyasından parçaları içe aktarır."""
        if not os.path.exists(file_path):
            return {"success": False, "error": f"Dosya bulunamadı: {file_path}"}
        
        try:
            # Excel'i oku
            new_parts = parse_xlsx(file_path, sheet_name=sheet_name)
            if not new_parts:
                return {"success": False, "error": "Excel'den parça okunamadı veya format hatalı."}
            
            # Veriyi güncelle
            self.data["parcalar"] = new_parts
            save_data(self.data)
            return {"success": True, "count": len(new_parts)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def run_optimization(self, profiles: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Seçili profiller (veya tümü) için optimizasyonu çalıştırır.
        """
        if not self.data.get("parcalar"):
            return {"success": False, "error": "Parça listesi boş."}
        
        stok_listesi = self.data.get("stok", [])
        if not stok_listesi:
            # Varsayılan stok (6000mm)
            stok_listesi = [{"cinsi": p["cinsi"], "stok_boyu": 6000, "adet": 1000} 
                            for p in self.data["parcalar"]]

        results = {}
        all_profiles = profiles or list(set(p["cinsi"] for p in self.data["parcalar"]))
        
        for profil in all_profiles:
            # O profile ait parçalar
            pp = [p for p in self.data["parcalar"] if p["cinsi"] == profil]
            if not pp: continue
            
            # O profile ait en iyi stok boyunu bul (basitleştirilmiş)
            stok_boyu = 6000
            for s in stok_listesi:
                if s["cinsi"] == profil:
                    stok_boyu = s["stok_boyu"]
                    break
            
            # Algoritmayı çağır (uzunluk, adet, poz)
            # Not: Bridge üzerinden çağrıldığında 'aciklama' lookup'ı için parcalar_data kullanılacak
            plist = [(p["uzunluk"], p["adet"], p["poz"]) for p in pp]
            
            try:
                sonuc = optimize_kesim(plist, stok_boyu, fire_payi=3)
                results[profil] = sonuc
            except Exception as e:
                results[profil] = {"error": str(e)}

        self.last_results = results
        return {"success": True, "results": results}

    def export_excel(self, file_path: str) -> Dict[str, Any]:
        """Tüm sonuçları Excel dosyasına aktarır."""
        if not self.last_results:
            return {"success": False, "error": "Önce optimizasyon çalıştırılmalı."}
        try:
            excel_export(
                self.last_results, 
                {p: 6000 for p in self.last_results}, # Basitleştirilmiş stok boyları
                3, self.data["parcalar"], file_path,
                proje_bilgileri=self.data.get("proje"),
                stok_data=self.data.get("stok")
            )
            return {"success": True, "path": file_path}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def export_pdf_card(self, file_path: str) -> Dict[str, Any]:
        """Operatör Kesim Kartı PDF üretir."""
        if not self.last_results:
            return {"success": False, "error": "Önce optimizasyon çalıştırılmalı."}
        try:
            success = pdf_kesim_karti_olustur(
                self.last_results, {p: 6000 for p in self.last_results},
                3, self.data["parcalar"], self.data.get("proje", {}), file_path
            )
            return {"success": success, "path": file_path}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def export_pdf_visual(self, profil: str, file_path: str) -> Dict[str, Any]:
        """Belirli bir profil için görsel kesim planı PDF üretir."""
        if not self.last_results or profil not in self.last_results:
            return {"success": False, "error": f"{profil} için sonuç bulunamadı."}
        try:
            success = pdf_gorsel_kesim_plani(
                profil, self.last_results[profil], 6000,
                self.data.get("proje", {}), file_path
            )
            return {"success": success, "path": file_path}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_text_report(self, profil: str) -> str:
        """Belirli bir profil için metin raporu üretir."""
        if not self.data.get("parcalar"):
            return "Hata: Veri bulunamadı."
        
        # Sonuçları geçici olarak hesapla (eğer kaydedilmemişse)
        # Gerçek uygulamada hafızadaki sonuçlar kullanılmalı
        opt = self.run_optimization([profil])
        if not opt["success"] or profil not in opt["results"]:
            return f"Hata: {profil} için optimizasyon yapılamadı."
        
        sonuc = opt["results"][profil]
        report = kesim_raporu_profil(
            profil, sonuc, self.data["parcalar"], 
            self.data.get("stok", []), fire_payi=3
        )
        return report
