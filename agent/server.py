from mcp.server.fastmcp import FastMCP
from .bridge import AgentBridge

# MCP Sunucusu Tanımla
mcp = FastMCP("CutOpt Pro Agent Gateway")
bridge = AgentBridge()

@mcp.tool()
def list_projects():
    """Mevcut projeleri listeler."""
    proyeler = bridge.list_projects()
    if not proyeler:
        return "Hiç proje bulunamadı."
    
    res = ["Mevcut Projeler:"]
    for p in proyeler:
        res.append(f"- Ad: {p['ad']} (Klasör: {p['klasor_adi']}, Parça: {p['parca_sayisi']})")
    return "\n".join(res)

@mcp.tool()
def select_project(name: str):
    """
    Belirtilen projeyi aktif hale getirir.
    Args:
        name: Proje adı
    """
    success = bridge.select_project(name)
    if success:
        return f"Proje '{name}' seçildi."
    return f"Hata: '{name}' adında bir proje bulunamadı."

@mcp.tool()
def import_excel_parts(file_path: str):
    """
    Excel dosyasından parça listesini içe aktarır.
    Args:
        file_path: Excel dosyasının tam yolu
    """
    res = bridge.import_excel(file_path)
    if res["success"]:
        return f"Başarılı! {res['count']} parça içe aktarıldı."
    return f"Hata: {res['error']}"

@mcp.tool()
def run_optimization(profile_name: str = None):
    """
    Kesim optimizasyonunu çalıştırır.
    Args:
        profile_name: (Opsiyonel) Sadece belirli bir profil için çalıştırır (örn: HEA100).
                     Boş bırakılırsa tüm profiller için çalışır.
    """
    profiles = [profile_name] if profile_name else None
    res = bridge.run_optimization(profiles)
    if res["success"]:
        profil_listesi = ", ".join(res["results"].keys())
        return f"Optimizasyon tamamlandı. İşlenen profiller: {profil_listesi}"
    return f"Hata: {res['error']}"

@mcp.tool()
def get_cut_report(profile_name: str):
    """
    Belirli bir profil için kesim planı raporunu döndürür.
    Args:
        profile_name: Raporu istenen profil adı (örn: HEA200)
    """
    return bridge.get_text_report(profile_name)

@mcp.tool()
def export_results_to_excel(file_path: str):
    """
    Tüm optimizasyon sonuçlarını detaylı bir Excel raporu olarak dışa aktarır.
    Args:
        file_path: Kaydedilecek Excel dosyasının tam yolu (örn: C:\\Raporlar\\sonuc.xlsx)
    """
    res = bridge.export_excel(file_path)
    if res["success"]:
        return f"Excel raporu başarıyla oluşturuldu: {file_path}"
    return f"Hata: {res['error']}"

@mcp.tool()
def export_operator_card_pdf(file_path: str):
    """
    Operatörler için teknik kesim talimatlarını içeren PDF kartı oluşturur.
    Args:
        file_path: Kaydedilecek PDF dosyasının tam yolu
    """
    res = bridge.export_pdf_card(file_path)
    if res["success"]:
        return f"Operatör kartı PDF başarıyla oluşturuldu: {file_path}"
    return f"Hata: {res['error']}"

@mcp.tool()
def export_visual_plan_pdf(profile_name: str, file_path: str):
    """
    Belirli bir profil için renkli görsel kesim şeması içeren PDF oluşturur.
    Args:
        profile_name: Profil adı (örn: IPE270)
        file_path: Kaydedilecek PDF dosyasının tam yolu
    """
    res = bridge.export_pdf_visual(profile_name, file_path)
    if res["success"]:
        return f"Görsel plan PDF başarıyla oluşturuldu: {file_path}"
    return f"Hata: {res['error']}"

if __name__ == "__main__":
    # Sunucuyu başlat (Stdio üzerinden ajanlarla konuşur)
    mcp.run()
