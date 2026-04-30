import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime

from backend.i18n import tr

def _log():
    from backend.log import log
    return log

# Excel özellikleri opsiyonel - openpyxl paketi gerekli
try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.chart import BarChart, PieChart, Reference
    from openpyxl.formatting.rule import CellIsRule
    _EXCEL_AVAILABLE = True
except ImportError:
    _EXCEL_AVAILABLE = False

from backend.config import PROFIL_STANDARTLARI, PROFIL_DB, get_kg_m, normalize_kod, _PROFIL_DB_NORM
from backend.algoritma import grupla_kesimler

# ─────────────────────────────────────────────
#  PARÇA LİSTESİ OKUYUCU
# ─────────────────────────────────────────────
def get_xlsx_sheets(filepath):
    """Excel dosyasındaki sayfa isimlerini döner."""
    if not _EXCEL_AVAILABLE:
        raise ImportError("openpyxl paketi yüklü değil.")
    try:
        from openpyxl import load_workbook
        wb = load_workbook(filepath, read_only=True, keep_links=False)
        return wb.sheetnames
    except Exception as e:
        _log().error(f"get_xlsx_sheets hatasi '{filepath}': {e}")
        return []

def parse_xlsx(filepath, sheet_name=None):
    """Parça listesi Excel dosyasını akıllıca okur.
    Sütun başlıklarına göre otomatik eşleştirme yapar.
    """
    if not _EXCEL_AVAILABLE:
        raise ImportError("openpyxl paketi yüklü değil.")

    results = []
    try:
        from openpyxl import load_workbook
        wb = load_workbook(filepath, data_only=True, read_only=True, keep_links=False)
        
        if sheet_name and sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
        else:
            ws = wb.active

        # --- AKILLI SÜTUN EŞLEME ---
        header_row = None
        mapping = {} 
        
        keywords = {
            "poz":     ["poz", "parça no", "marka", "id", "pos", "no", "etiket", "markalama", "pz"],
            "cinsi":   ["cinsi", "profil", "tip", "section", "shape", "material", "malzeme", "mazleme", "parça adı", "adı"],
            "uzunluk": ["uzunluk", "boy", "length", "mm", "l(mm)", "l (mm)", "kesim boyu", "size"],
            "adet":    ["adet", "miktar", "qty", "count", "quantity", "pcs", "tane", "sayı", "sayi", "ad.", "ad ", "qnt", "toplam"],
            "kalite":  ["kalite", "grade", "kal", "malz.", "çelik", "s235", "s355"],
            "aciklama":["açıklama", "not", "description", "remark", "info", "detay", "notlar", "bilgi", "açiklama"]
        }

        for row_idx, row in enumerate(ws.iter_rows(min_row=1, max_row=20, values_only=True), 1):
            temp_mapping = {}
            found_count = 0
            for col_idx, cell_val in enumerate(row):
                if cell_val is None: continue
                val_lower = str(cell_val).strip().lower()
                for field, keys in keywords.items():
                    if any(k in val_lower for k in keys):
                        if field not in temp_mapping:
                            temp_mapping[field] = col_idx
                            if field not in ["aciklama", "kalite"]:
                                found_count += 1
            if found_count >= 3:
                header_row = row_idx
                mapping = temp_mapping
                break

        if not header_row:
            mapping = {"poz": 0, "cinsi": 1, "uzunluk": 3, "adet": 4, "kalite": 5}
            header_row = 1

        for row in ws.iter_rows(min_row=header_row + 1, values_only=True):
            c_idx = mapping.get("cinsi")
            u_idx = mapping.get("uzunluk")
            if c_idx is None or u_idx is None: continue
            if len(row) <= max(c_idx, u_idx): continue
            if row[c_idx] is None or row[u_idx] is None: continue

            try:
                cinsi_ham = str(row[c_idx]).strip()
                
                # PL (Plaka) filtrelemesi: PL ile başlayanları atla
                if cinsi_ham.upper().startswith("PL"):
                    continue

                cinsi_norm = normalize_kod(cinsi_ham)
                pk = _PROFIL_DB_NORM.get(cinsi_norm)
                cinsi = pk["kod"] if pk else cinsi_ham

                p_idx = mapping.get("poz")
                a_idx = mapping.get("adet")
                k_idx = mapping.get("kalite")
                desc_idx = mapping.get("aciklama")

                poz = str(row[p_idx]).strip() if (p_idx is not None and p_idx < len(row) and row[p_idx] is not None) else ""
                adet = int(float(row[a_idx])) if (a_idx is not None and a_idx < len(row) and row[a_idx] is not None) else 1
                uzunluk = int(float(row[u_idx]))
                kalite = str(row[k_idx]).strip() if (k_idx is not None and k_idx < len(row) and row[k_idx] is not None) else "S235JR"
                aciklama = str(row[desc_idx]).strip() if (desc_idx is not None and desc_idx < len(row) and row[desc_idx] is not None) else ""

                if uzunluk <= 0: continue
                results.append({
                    "poz": poz, "cinsi": cinsi, "uzunluk": uzunluk,
                    "adet": adet, "kalite": kalite, "aciklama": aciklama
                })
            except: continue
                
    except Exception as e:
        _log().error(f"parse_xlsx hatasi '{filepath}': {e}")
        raise RuntimeError(f"Excel okuma hatasi: {e}")
    return results

# ─────────────────────────────────────────────
#  KESİM RAPORU EXCEL EXPORT
# ─────────────────────────────────────────────
def excel_export(tum_sonuclar, stok_boylari, fire_payi, parcalar_data, dosya_yolu, proje_bilgileri=None, stok_data=None):
    """Hafizadaki tum profilleri 3 sayfali Excel raporuna yazar."""
    _log().info(f"excel_export: {len(tum_sonuclar)} profil → {dosya_yolu}")
    proje      = proje_bilgileri or {}
    proje_ismi = proje.get("proje_ismi", tr("proje_varsayilan_isim")) or tr("proje_varsayilan_isim")
    # Geriye uyumluluk: eski çağrılar tek int geçebilir
    if isinstance(stok_boylari, int):
        _sb = stok_boylari
        stok_boylari = {p: _sb for p in tum_sonuclar}
    firma_ismi = proje.get("firma_ismi",     "") or ""
    yuklenici  = proje.get("yuklenici_firma","") or ""
    hazirlayan = proje.get("hazirlayan",     "") or ""

    # Renk paleti
    CK  = "151a1e"; CA  = "2d7dd2"; CAC = "dbeeff"
    CYA = "e0f5ec"; CR  = "e05252"; CRA = "fdeaea"
    CGR = "2e3740"; CGA = "f0f4f8"; CBY = "FFFFFF"

    thin = Side(style="thin", color="CCCCCC")
    def hf(bold=True, color=CBY, size=10): return Font(name="Arial", bold=bold, color=color, size=size)
    def cf(color="1a1a1a", size=9):        return Font(name="Arial", color=color, size=size)
    def fl(h):  return PatternFill("solid", start_color=h, fgColor=h)
    def bd():   return Border(left=thin, right=thin, top=thin, bottom=thin)
    def ct():   return Alignment(horizontal="center", vertical="center", wrap_text=True)
    def lf():   return Alignment(horizontal="left",   vertical="center")

    zaman = datetime.now().strftime("%d.%m.%Y %H:%M")
    wb    = Workbook()

    # ══ SAYFA 1 — MALZEME İHTİYAÇ LİSTESİ ══
    ws = wb.active
    ws.title = tr("xls_malzeme_listesi")
    ws.sheet_view.showGridLines = False

    proje_satirlar = [
        (tr("rpr_proje"),     proje_ismi), (tr("rpr_firma"),      firma_ismi),
        (tr("rpr_yuklenici"), yuklenici),  (tr("rpr_hazirlayan"), hazirlayan),
        (tr("rpr_tarih"),     zaman),
        (tr("xls_testere_payi"), f"{fire_payi} mm"),
    ]
    proje_satirlar = [(k, v) for k, v in proje_satirlar if v]

    for ri, (k, v) in enumerate(proje_satirlar):
        ws.merge_cells(f"A{ri+1}:C{ri+1}")
        ws.merge_cells(f"D{ri+1}:J{ri+1}")
        lbl = ws.cell(row=ri+1, column=1, value=k)
        lbl.font      = Font(name="Arial", bold=True, size=9, color="7aaed4")
        lbl.fill      = fl(CK)
        lbl.alignment = Alignment(horizontal="right", vertical="center")
        val = ws.cell(row=ri+1, column=4, value=v)
        val.font      = Font(name="Arial", bold=True, size=9, color=CBY)
        val.fill      = fl(CK)
        val.alignment = lf()
        ws.row_dimensions[ri+1].height = 16

    br = len(proje_satirlar) + 2
    basliklar = ["#", tr("xls_profil"), tr("xls_profil"),
                 tr("xls_kalite"), tr("xls_stok_boyu"),
                 tr("xls_cubuk_adet"), tr("xls_toplam_boy"), tr("xls_fire"),
                 "kg/m", tr("xls_agirlik"), "TL/m", tr("xls_maliyet")]
    col_widths = [5,16,24,10,15,16,15,18,20,18,18,16]
    for ci,(b,w) in enumerate(zip(basliklar,col_widths),1):
        c = ws.cell(row=br, column=ci, value=b)
        c.font = hf(); c.fill = fl(CA); c.alignment = ct(); c.border = bd()
        ws.column_dimensions[get_column_letter(ci)].width = w
    ws.row_dimensions[br].height = 28

    tgc=tgb=tgf=tgk=tmm=0
    tgmaliyet=0.0
    rows=[]
    if not isinstance(tum_sonuclar, dict):
        raise ValueError(f"excel_export: tum_sonuclar dict olmalı, {type(tum_sonuclar)} geldi")
    for idx,(profil,sonuc) in enumerate(tum_sonuclar.items(),1):
        from collections import defaultdict as _dd
        grp = _dd(list)
        for s in sonuc:
            kal_s  = s.get("kalite", "S235JR")
            sb_s   = s.get("stok_boyu", stok_boylari.get(profil, 6000))
            grp[(kal_s, sb_s)].append(s)
        tan = next((p["tanim"] for p in PROFIL_DB if p["kod"]==profil), profil)
        kgm = get_kg_m(profil)
        for (kal_s, sb_s), cubuklar in sorted(grp.items()):
            tc  = len(cubuklar)
            tf  = sum(s["fire"] for s in cubuklar)
            tbm = round((tc * sb_s) / 1000, 2)
            tkg = round(tbm * kgm, 2)
            try:
                # Maliyet: sadece kaynak=="std" çubuklar
                std_cubuklar = [s for s in cubuklar if s.get("kaynak") == "std"]
                fiyat_m = std_cubuklar[0].get("fiyat_m", 0.0) if std_cubuklar else 0.0
                if fiyat_m == 0.0 and stok_data:
                    fiyat_m = next((s.get("fiyat_m", 0) for s in stok_data
                                    if s.get("cinsi") == profil
                                    and s.get("kalite", "S235JR") == kal_s
                                    and s.get("stok_boyu") == sb_s
                                    and s.get("fiyat_m", 0) > 0), 0.0)
                std_tbm = round(len(std_cubuklar) * sb_s / 1000, 2)
                maliyet = round(std_tbm * fiyat_m, 2) if fiyat_m > 0 else 0.0
                rows.append([idx, profil, tan, kal_s, sb_s, tc, tbm, tf, kgm, tkg,
                             fiyat_m if fiyat_m > 0 else "",
                             maliyet  if maliyet  > 0 else ""])
            except Exception as _e:
                _log().warning(f"excel_export satır atlandı [{profil}]: {_e}")
                rows.append([idx, profil, tan, kal_s, sb_s, tc, tbm, tf, kgm, tkg, "", ""])
            tgc+=tc; tgb+=tbm; tgf+=tf; tgk+=tkg; tmm+=tc*sb_s
            tgmaliyet += maliyet
            idx = ""

    for ri,satir in enumerate(rows):
        r  = br+1+ri
        bg = CGA if ri%2==0 else CBY
        for ci,val in enumerate(satir,1):
            c = ws.cell(row=r, column=ci, value=val)
            c.font=cf(); c.fill=fl(bg); c.border=bd()
            c.alignment = ct() if ci!=3 else lf()
        ws.row_dimensions[r].height=22

    tot = br+1+len(rows)
    ws.row_dimensions[tot].height=26
    toplam_vals = ["", tr("rpr_genel_toplam"), "", "", "",
                   tgc, round(tgb,2), tgf, "", round(tgk,2),
                   "", round(tgmaliyet,2) if tgmaliyet > 0 else ""]
    for ci,v in enumerate(toplam_vals, 1):
        c=ws.cell(row=tot,column=ci,value=v)
        c.font=hf(color="1a1a1a"); c.fill=fl(CAC); c.border=bd(); c.alignment=ct()

    fire_orani = round((tgf/tmm*100),2) if tmm>0 else 0.0
    fr=tot+1
    ws.row_dimensions[fr].height=26
    ws.merge_cells(f"A{fr}:E{fr}")
    c=ws[f"A{fr}"]; c.value=tr("rpr_toplam_fire_orani")
    c.font=hf(); c.fill=fl(CR); c.alignment=ct(); c.border=bd()
    ws.merge_cells(f"F{fr}:L{fr}")
    c=ws[f"F{fr}"]; c.value=f"%{fire_orani}  ({tgf} mm {tr('rpr_fire')} / {tmm} mm {tr('rpr_toplam')})"
    c.font=hf(color=CR); c.fill=fl(CRA); c.alignment=ct(); c.border=bd()

    # ══ SAYFA 2 — PARÇA BAZLI DÖKÜM ══
    ws2=wb.create_sheet(tr("rpr_parca_bazli_dokum"))
    ws2.sheet_view.showGridLines=False
    for i,w in enumerate([8,18,24,16,12,12,14],1):
        ws2.column_dimensions[get_column_letter(i)].width=w

    cur=1
    for profil in tum_sonuclar:
        ws2.merge_cells(f"A{cur}:G{cur}")
        c=ws2[f"A{cur}"]; c.value=f"  {profil}"
        c.font=hf(size=10); c.fill=fl(CGR); c.alignment=lf(); c.border=bd()
        ws2.row_dimensions[cur].height=24; cur+=1
        for ci,h in enumerate(["#", tr("xls_poz_no"), tr("xls_profil"),
                                tr("xls_uzunluk"), tr("xls_adet"),
                                tr("xls_kalite"), tr("xls_agirlik")], 1):
            c=ws2.cell(row=cur,column=ci,value=h)
            c.font=hf(size=9); c.fill=fl(CA); c.alignment=ct(); c.border=bd()
        ws2.row_dimensions[cur].height=22; cur+=1
        pp=[p for p in parcalar_data if p["cinsi"]==profil]
        ta=0; tpkg=0.0
        for pi,p in enumerate(pp):
            bg=CGA if pi%2==0 else CBY
            kgm=get_kg_m(p["cinsi"])
            pkg=round((p["uzunluk"]/1000)*kgm*p["adet"],3)
            for ci,v in enumerate([pi+1,p["poz"],p["cinsi"],p["uzunluk"],
                                    p["adet"],p.get("kalite","S235JR"),pkg],1):
                c=ws2.cell(row=cur,column=ci,value=v)
                c.font=cf(); c.fill=fl(bg); c.alignment=ct(); c.border=bd()
            ws2.row_dimensions[cur].height=20; ta+=p["adet"]; tpkg+=pkg; cur+=1
        for ci,v in enumerate(["", tr("rpr_col_toplam"), "", "", ta, "", round(tpkg,2)], 1):
            c=ws2.cell(row=cur,column=ci,value=v)
            c.font=hf(color="1a1a1a"); c.fill=fl(CYA); c.border=bd(); c.alignment=ct()
        ws2.row_dimensions[cur].height=22; cur+=2

    # ══ SAYFA 3 — KESİM PLANI ══
    ws3=wb.create_sheet(tr("xls_kesim_plani"))
    ws3.sheet_view.showGridLines=False
    for i,w in enumerate([8,18,52,14,12,10],1):
        ws3.column_dimensions[get_column_letter(i)].width=w

    cur3=1
    for profil,sonuc in tum_sonuclar.items():
        ws3.merge_cells(f"A{cur3}:F{cur3}")
        sb_p = sonuc[0].get("stok_boyu", stok_boylari.get(profil, 6000)) if sonuc else stok_boylari.get(profil, 6000)
        c=ws3[f"A{cur3}"]; c.value=f"  {profil}  —  Stok Boyu: {sb_p} mm"
        c.font=hf(size=10); c.fill=fl(CGR); c.alignment=lf(); c.border=bd()
        ws3.row_dimensions[cur3].height=24; cur3+=1
        for ci,h in enumerate(["#", tr("xls_profil"), tr("xls_kesimler"),
                                tr("xls_kullanilan"), tr("xls_fire"), tr("xls_verimlilik")], 1):
            c=ws3.cell(row=cur3,column=ci,value=h)
            c.font=hf(size=9); c.fill=fl(CA); c.alignment=ct(); c.border=bd()
        ws3.row_dimensions[cur3].height=22; cur3+=1
        for gi,(adet,ks,_sb2,kull,fire,verim) in enumerate(grupla_kesimler(sonuc)):
            bg=CGA if gi%2==0 else CBY
            for ci,v in enumerate([f"{adet}x",profil,ks,kull,fire,verim],1):
                c=ws3.cell(row=cur3,column=ci,value=v)
                c.font=cf(); c.fill=fl(bg)
                c.alignment=ct() if ci!=3 else lf(); c.border=bd()
            ws3.row_dimensions[cur3].height=20; cur3+=1
        cur3+=1

    # ── Koşullu formatlama: ws3 Verim % sütunu (F)
    cf_red    = PatternFill("solid", start_color="FDEAEA", fgColor="FDEAEA")
    cf_orange = PatternFill("solid", start_color="FFF3CD", fgColor="FFF3CD")
    cf_green  = PatternFill("solid", start_color="E0F5EC", fgColor="E0F5EC")
    ws3.conditional_formatting.add(f"F1:F{cur3}", CellIsRule(operator='lessThan',           formula=['85'], fill=cf_red))
    ws3.conditional_formatting.add(f"F1:F{cur3}", CellIsRule(operator='between',             formula=['85', '95'], fill=cf_orange))
    ws3.conditional_formatting.add(f"F1:F{cur3}", CellIsRule(operator='greaterThanOrEqual',  formula=['95'], fill=cf_green))

    # ── Profil istatistiklerini topla (Dashboard / Grafikler / Maliyet için)
    profil_stats = {}
    for profil, sonuc in tum_sonuclar.items():
        if not sonuc:
            continue
        sb_p   = sonuc[0].get("stok_boyu", stok_boylari.get(profil, 6000))
        tc_p   = len(sonuc)
        tf_p   = sum(s["fire"] for s in sonuc)
        tot_p  = tc_p * sb_p
        verim_p= round((tot_p - tf_p) / tot_p * 100, 1) if tot_p > 0 else 0.0
        profil_stats[profil] = {
            "tanim":    next((p["tanim"] for p in PROFIL_DB if p["kod"] == profil), profil),
            "cubuklar": tc_p,
            "fire_mm":  tf_p,
            "total_mm": tot_p,
            "verim":    verim_p,
            "kgm":      get_kg_m(profil),
            "maliyet":  0.0,
        }
    for row_r in rows:
        p_r = row_r[1]
        if p_r in profil_stats and isinstance(row_r[11], (int, float)):
            profil_stats[p_r]["maliyet"] += row_r[11]

    profil_sirali    = sorted(profil_stats.items(), key=lambda x: x[1]["cubuklar"], reverse=True)
    ortalama_verim   = round(sum(ps["verim"] for _, ps in profil_sirali) / len(profil_sirali), 1) if profil_sirali else 0.0

    # ══ SAYFA 4 — DASHBOARD ══════════════════════════════════════════════════
    ws4 = wb.create_sheet("Dashboard")
    ws4.sheet_view.showGridLines = False
    for i, w in enumerate([3, 32, 26, 16, 16, 18, 3], 1):
        ws4.column_dimensions[get_column_letter(i)].width = w

    dr = 1
    # Başlık
    ws4.merge_cells(f"B{dr}:F{dr}")
    c = ws4.cell(row=dr, column=2, value=f"CutOpt Pro — {tr('rpr_proje')} {tr('rpr_ozet')}")
    c.font      = Font(name="Arial", bold=True, size=16, color="2d7dd2")
    c.alignment = Alignment(horizontal="left", vertical="center")
    ws4.row_dimensions[dr].height = 38; dr += 1

    ws4.merge_cells(f"B{dr}:F{dr}")
    c = ws4.cell(row=dr, column=2, value=f"{proje_ismi}  |  {zaman}")
    c.font      = Font(name="Arial", size=10, color="888888")
    c.alignment = Alignment(horizontal="left", vertical="center")
    ws4.row_dimensions[dr].height = 20; dr += 2

    # Özet metrikler
    ws4.merge_cells(f"B{dr}:F{dr}")
    c = ws4.cell(row=dr, column=2, value=tr("xls_proje").upper() + " " + tr("rpr_ozet"))
    c.font      = Font(name="Arial", bold=True, size=11, color="FFFFFF")
    c.fill      = fl(CA); c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws4.row_dimensions[dr].height = 28; dr += 1

    metrikler = [
        (tr("rpr_col_profil") + " (tip)",     f"{len(tum_sonuclar)} tip"),
        (tr("rpr_toplam_cubuk"),              f"{tgc} {tr('rpr_cubuk')}"),
        (tr("rpr_col_agirlik"),               f"{round(tgk, 2):,.2f} kg"),
        (tr("rpr_col_maliyet"),               f"\u20ba{round(tgmaliyet, 2):,.2f}" if tgmaliyet > 0 else "\u2014"),
        (tr("rpr_fire_dagilimi"),             f"%{fire_orani}"),
        (tr("rpr_ort_verimlilik"),            f"%{ortalama_verim}"),
        (tr("xls_testere_payi"),              f"{fire_payi} mm"),
    ]
    thin_b = Side(style="thin", color="E0E0E0")
    for mi, (baslik, deger) in enumerate(metrikler):
        bg_m = CGA if mi % 2 == 0 else CBY
        cb = ws4.cell(row=dr, column=2, value=baslik)
        cb.font      = Font(name="Arial", bold=True, size=10, color="2e3740")
        cb.fill      = fl(bg_m); cb.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        cb.border    = Border(bottom=thin_b)
        ws4.merge_cells(f"C{dr}:F{dr}")
        cv = ws4.cell(row=dr, column=3, value=deger)
        cv.font      = Font(name="Arial", bold=True, size=10, color="2d7dd2")
        cv.fill      = fl(bg_m); cv.alignment = Alignment(horizontal="left", vertical="center", indent=1)
        cv.border    = Border(bottom=thin_b)
        ws4.row_dimensions[dr].height = 24; dr += 1
    dr += 1

    # Profil bazlı özet tablo
    ws4.merge_cells(f"B{dr}:F{dr}")
    c = ws4.cell(row=dr, column=2, value=tr("rpr_profil") + " " + tr("rpr_ozet"))
    c.font      = Font(name="Arial", bold=True, size=11, color="FFFFFF")
    c.fill      = fl(CGR); c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws4.row_dimensions[dr].height = 28; dr += 1

    for ci4, hdr4 in enumerate([tr("xls_profil"), tr("xls_profil"),
                                  tr("xls_cubuk_adet"), tr("xls_verimlilik"),
                                  tr("xls_maliyet")], 2):
        c = ws4.cell(row=dr, column=ci4, value=hdr4)
        c.font = hf(size=9); c.fill = fl(CA); c.alignment = ct(); c.border = bd()
    ws4.row_dimensions[dr].height = 24; dr += 1

    for pi4, (profil4, ps4) in enumerate(profil_sirali):
        bg4 = CGA if pi4 % 2 == 0 else CBY
        v4  = ps4["verim"]
        vc4 = "27ae60" if v4 >= 95 else ("e67e22" if v4 >= 85 else "e74c3c")
        vals4 = [profil4, ps4["tanim"][:30], ps4["cubuklar"],
                 f"%{v4}", f"\u20ba{ps4['maliyet']:,.2f}" if ps4["maliyet"] > 0 else "\u2014"]
        for ci4, val4 in enumerate(vals4, 2):
            c = ws4.cell(row=dr, column=ci4, value=val4)
            c.font = Font(name="Arial", size=9, color=vc4 if ci4 == 5 else "1a1a1a",
                          bold=(ci4 == 5))
            c.fill = fl(bg4)
            c.alignment = Alignment(horizontal="left" if ci4 == 3 else "center", vertical="center")
            c.border = bd()
        ws4.row_dimensions[dr].height = 20; dr += 1

    # ══ SAYFA 5 — GRAFİKLER ══════════════════════════════════════════════════
    ws5 = wb.create_sheet("Grafikler")
    ws5.sheet_view.showGridLines = False
    for i, w in enumerate([18, 16, 16, 16, 16, 16, 16, 16], 1):
        ws5.column_dimensions[get_column_letter(i)].width = w

    # ── Veri tablosu: A=Profil, B=Verimlilik%, C=Fire Oranı%, D=Ağırlık(kg), E=Çubuk
    for ci5, hdr5 in enumerate(["Profil", "Verimlilik (%)", "Fire Oranı (%)", "Ağırlık (kg)", "Çubuk Sayısı"], 1):
        c = ws5.cell(row=1, column=ci5, value=hdr5)
        c.font = hf(size=9); c.fill = fl(CA); c.alignment = ct()

    chart_limit = min(len(profil_sirali), 15)
    for gi5, (profil5, ps5) in enumerate(profil_sirali[:chart_limit], 2):
        fire_rate5  = round(ps5["fire_mm"] / ps5["total_mm"] * 100, 1) if ps5["total_mm"] > 0 else 0.0
        agirlik_kg5 = round(ps5["total_mm"] / 1000 * ps5["kgm"], 2)
        ws5.cell(row=gi5, column=1, value=profil5)
        ws5.cell(row=gi5, column=2, value=ps5["verim"])
        ws5.cell(row=gi5, column=3, value=fire_rate5)
        ws5.cell(row=gi5, column=4, value=agirlik_kg5)
        ws5.cell(row=gi5, column=5, value=ps5["cubuklar"])

    data_end5 = chart_limit + 1
    pie_base  = data_end5 + 2   # yardımcı pasta tabloları başlangıç satırı

    # ── Yardımcı Tablo A: Kullanılan vs Fire (cols A-B)
    ws5.cell(row=pie_base,     column=1, value="Bölüm")
    ws5.cell(row=pie_base,     column=2, value="Miktar (mm)")
    ws5.cell(row=pie_base + 1, column=1, value="Kullanılan")
    ws5.cell(row=pie_base + 1, column=2, value=sum(ps["total_mm"] - ps["fire_mm"] for _, ps in profil_sirali))
    ws5.cell(row=pie_base + 2, column=1, value="Fire")
    ws5.cell(row=pie_base + 2, column=2, value=sum(ps["fire_mm"] for _, ps in profil_sirali))

    # ── Yardımcı Tablo B: Ağırlık dağılımı profil bazlı (cols D-E)
    ws5.cell(row=pie_base, column=4, value="Profil")
    ws5.cell(row=pie_base, column=5, value="Ağırlık (kg)")
    for ai5, (profil5, ps5) in enumerate(profil_sirali[:chart_limit], 1):
        ws5.cell(row=pie_base + ai5, column=4, value=profil5)
        ws5.cell(row=pie_base + ai5, column=5, value=round(ps5["total_mm"] / 1000 * ps5["kgm"], 2))

    # ── Yardımcı Tablo C: Maliyet dağılımı (cols G-H, sadece fiyat verisi varsa)
    has_maliyet = any(ps["maliyet"] > 0 for _, ps in profil_sirali)
    if has_maliyet:
        ws5.cell(row=pie_base, column=7, value="Profil")
        ws5.cell(row=pie_base, column=8, value="Maliyet (TL)")
        for mi5, (profil5, ps5) in enumerate(profil_sirali[:chart_limit], 1):
            ws5.cell(row=pie_base + mi5, column=7, value=profil5)
            ws5.cell(row=pie_base + mi5, column=8, value=ps5["maliyet"])

    if chart_limit > 0:
        cats5 = Reference(ws5, min_col=1, min_row=2, max_row=data_end5)

        # ── Chart 1: Verimlilik % — yatay bar (sol üst, "F2")
        bar1 = BarChart(); bar1.type = "bar"; bar1.style = 10
        bar1.title = "Profil Bazlı Verimlilik (%)"; bar1.grouping = "clustered"
        bar1.x_axis.title = "Verimlilik (%)"    # yatay = değer ekseni
        bar1.x_axis.scaling.min = 0; bar1.x_axis.scaling.max = 100
        bar1.width = 20; bar1.height = 13
        bar1.add_data(Reference(ws5, min_col=2, max_col=2, min_row=1, max_row=data_end5), titles_from_data=True)
        bar1.set_categories(cats5)
        ws5.add_chart(bar1, "F2")

        # ── Chart 2: Fire Oranı % — yatay bar (sağ üst, "R2")
        bar2 = BarChart(); bar2.type = "bar"; bar2.style = 10
        bar2.title = "Profil Bazlı Fire Oranı (%)"; bar2.grouping = "clustered"
        bar2.x_axis.title = "Fire Oranı (%)"    # auto-scale: fire %2-15, farklar belirgin
        bar2.x_axis.scaling.min = 0
        bar2.width = 20; bar2.height = 13
        bar2.add_data(Reference(ws5, min_col=3, max_col=3, min_row=1, max_row=data_end5), titles_from_data=True)
        bar2.set_categories(cats5)
        ws5.add_chart(bar2, "R2")

        # ── Chart 3: Kullanılan vs Fire — pasta (sol alt, "F27")
        pie1 = PieChart(); pie1.style = 10
        pie1.title = "Malzeme Kullanımı vs Fire"
        pie1.width = 16; pie1.height = 13
        pie1.add_data(Reference(ws5, min_col=2, min_row=pie_base, max_row=pie_base + 2), titles_from_data=True)
        pie1.set_categories(Reference(ws5, min_col=1, min_row=pie_base + 1, max_row=pie_base + 2))
        ws5.add_chart(pie1, "F27")

        # ── Chart 4: Ağırlık dağılımı — pasta (sağ alt, "R27")
        pie2 = PieChart(); pie2.style = 10
        pie2.title = "Profil Bazlı Ağırlık Dağılımı (kg)"
        pie2.width = 16; pie2.height = 13
        pie2.add_data(Reference(ws5, min_col=5, min_row=pie_base, max_row=pie_base + chart_limit), titles_from_data=True)
        pie2.set_categories(Reference(ws5, min_col=4, min_row=pie_base + 1, max_row=pie_base + chart_limit))
        ws5.add_chart(pie2, "R27")

        # ── Chart 5: Maliyet dağılımı — pasta (opsiyonel, "X27")
        if has_maliyet:
            pie3 = PieChart(); pie3.style = 10
            pie3.title = "Profil Bazlı Maliyet Dağılımı (TL)"
            pie3.width = 16; pie3.height = 13
            pie3.add_data(Reference(ws5, min_col=8, min_row=pie_base, max_row=pie_base + chart_limit), titles_from_data=True)
            pie3.set_categories(Reference(ws5, min_col=7, min_row=pie_base + 1, max_row=pie_base + chart_limit))
            ws5.add_chart(pie3, "X27")

    # ══ SAYFA 6 — MALİYET ANALİZİ ═══════════════════════════════════════════
    ws6 = wb.create_sheet(tr("xls_maliyet_analizi"))
    ws6.sheet_view.showGridLines = False
    for i, w in enumerate([5, 18, 28, 14, 16, 18, 18, 18], 1):
        ws6.column_dimensions[get_column_letter(i)].width = w

    mr = 1
    ws6.merge_cells(f"A{mr}:H{mr}")
    c = ws6.cell(row=mr, column=1, value="MALİYET ANALİZİ")
    c.font = hf(size=14); c.fill = fl(CK); c.alignment = ct()
    ws6.row_dimensions[mr].height = 34; mr += 1

    ws6.merge_cells(f"A{mr}:H{mr}")
    c = ws6.cell(row=mr, column=1, value=f"{proje_ismi}  |  {zaman}")
    c.font = Font(name="Arial", size=9, color="888888"); c.fill = fl(CK)
    c.alignment = ct()
    ws6.row_dimensions[mr].height = 18; mr += 2

    for ci6, hdr6 in enumerate(["#", "Profil", "Tanım", "Çubuk",
                                 "Toplam Boy (m)", "Birim Fiyat (TL/m)",
                                 "Maliyet (TL)", "Fire Maliyeti (TL)"], 1):
        c = ws6.cell(row=mr, column=ci6, value=hdr6)
        c.font = hf(size=9); c.fill = fl(CA); c.alignment = ct(); c.border = bd()
    ws6.row_dimensions[mr].height = 30; mr += 1

    toplam_mal6 = 0.0; toplam_fire_mal6 = 0.0
    for mi6, (profil6, ps6) in enumerate(profil_sirali, 1):
        bg6 = CGA if mi6 % 2 == 1 else CBY
        boy_m6   = round(ps6["total_mm"] / 1000, 2)
        fire_m6  = round(ps6["fire_mm"]  / 1000, 2)
        fiyat6   = next((row_r[10] for row_r in rows
                         if row_r[1] == profil6 and isinstance(row_r[10], (int, float)) and row_r[10] > 0), 0.0)
        fire_mal6 = round(fire_m6 * fiyat6, 2) if fiyat6 > 0 else 0.0
        toplam_mal6      += ps6["maliyet"]
        toplam_fire_mal6 += fire_mal6

        satir6 = [mi6, profil6, ps6["tanim"][:30], ps6["cubuklar"],
                  boy_m6,
                  fiyat6   if fiyat6   > 0 else "",
                  ps6["maliyet"] if ps6["maliyet"] > 0 else "",
                  fire_mal6 if fire_mal6 > 0 else ""]
        for ci6, val6 in enumerate(satir6, 1):
            c = ws6.cell(row=mr, column=ci6, value=val6)
            c.font = cf(); c.fill = fl(bg6)
            c.alignment = lf() if ci6 in (2, 3) else ct(); c.border = bd()
        ws6.row_dimensions[mr].height = 20; mr += 1

    # Genel toplam
    tot6 = [" ", "GENEL TOPLAM", "",
            sum(ps["cubuklar"] for _, ps in profil_sirali),
            round(sum(ps["total_mm"] for _, ps in profil_sirali) / 1000, 2),
            "",
            round(toplam_mal6, 2)      if toplam_mal6      > 0 else "",
            round(toplam_fire_mal6, 2) if toplam_fire_mal6 > 0 else ""]
    for ci6, v6 in enumerate(tot6, 1):
        c = ws6.cell(row=mr, column=ci6, value=v6)
        c.font = hf(color="1a1a1a"); c.fill = fl(CAC); c.alignment = ct(); c.border = bd()
    ws6.row_dimensions[mr].height = 26; mr += 2

    # Fire maliyet uyarı satırı
    if toplam_fire_mal6 > 0 and toplam_mal6 > 0:
        fire_pct6 = round(toplam_fire_mal6 / toplam_mal6 * 100, 1)
        ws6.merge_cells(f"A{mr}:H{mr}")
        c = ws6.cell(row=mr, column=1,
                     value=f"Fire Maliyeti: \u20ba{toplam_fire_mal6:,.2f}  "
                           f"(%{fire_pct6} toplam maliyetin \u20ba{toplam_mal6:,.2f})")
        c.font = Font(name="Arial", bold=True, size=10, color=CR)
        c.fill = fl(CRA); c.alignment = ct()
        ws6.row_dimensions[mr].height = 26

    wb.save(dosya_yolu)
