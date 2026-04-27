"""
pdf_export.py — PDF Rapor Üretimi
===================================
ReportLab ile profesyonel PDF kesim kartları ve raporlar.

Özellikler:
- Operatör kesim kartı (kesim talimatları)
- Malzeme listesi (sipariş formu)
- Görsel kesim planı (renkli şemalar)
- QR kod ile proje bilgisi

Gerekli paketler: reportlab, qrcode, pillow
"""

import io
import os
from datetime import datetime

from backend.i18n import tr

# PDF özellikleri opsiyonel - reportlab paketi gerekli
try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib import colors
    from reportlab.platypus import (
        SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer,
        PageBreak, Image, KeepTogether
    )
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    _PDF_AVAILABLE = True
except ImportError:
    _PDF_AVAILABLE = False

# QR kod opsiyonel
try:
    import qrcode
    _QR_AVAILABLE = True
except ImportError:
    _QR_AVAILABLE = False

from backend.config import get_kg_m, RENKLER
from backend.algoritma import grupla_kesimler, kesim_uzunluk, kesim_poz


def _log():
    from backend.log import log
    return log


# ─────────────────────────────────────────────
#  QR KOD OLUŞTURUCU
# ─────────────────────────────────────────────
def qr_kod_olustur(proje_bilgileri: dict) -> io.BytesIO:
    """
    Proje bilgilerinden QR kod oluşturur.
    Döner: BytesIO (PNG image)
    """
    if not _QR_AVAILABLE:
        raise ImportError("QR kod özelliği için 'qrcode' paketi gerekli. Kurmak için: pip install qrcode[pil]")

    proje_ismi = proje_bilgileri.get("proje_ismi", "")
    firma_ismi = proje_bilgileri.get("firma_ismi", "")
    hazirlayan = proje_bilgileri.get("hazirlayan", "")

    qr_veri = f"CutOpt Pro - {proje_ismi}"
    if firma_ismi:
        qr_veri += f"\nFirma: {firma_ismi}"
    if hazirlayan:
        qr_veri += f"\nHazırlayan: {hazirlayan}"

    qr = qrcode.QRCode(version=1, box_size=10, border=2)
    qr.add_data(qr_veri)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")

    # PIL Image → BytesIO
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    return buf


# ─────────────────────────────────────────────
#  BAŞLIK ÇİZİCİ (Her Sayfada)
# ─────────────────────────────────────────────
def pdf_baslik_ciz(c: "canvas.Canvas", proje_bilgileri: dict, baslik_text: str):
    """
    Her PDF sayfasının üst kısmına logo + proje bilgileri çizer.
    """
    W, H = A4
    # Daha geniş header alanı
    c.setFillColor(colors.HexColor("#131c2e"))
    c.rect(0, H - 100, W, 100, fill=True, stroke=False)

    # Logo text (daha yukarıda)
    c.setFillColor(colors.HexColor("#56c8f5"))
    c.setFont("Helvetica-Bold", 16)
    c.drawString(20*mm, H - 20*mm, "CutOpt Pro")

    c.setFillColor(colors.HexColor("#f97316"))
    c.setFont("Helvetica-Bold", 8)
    c.drawString(20*mm, H - 24*mm, "PROFESSIONAL CUTTING OPTIMIZER")

    # Proje bilgileri (sağ üstte)
    c.setFillColor(colors.white)
    c.setFont("Helvetica", 8)

    proje_ismi = proje_bilgileri.get("proje_ismi", "Proje")
    firma_ismi = proje_bilgileri.get("firma_ismi", "")

    # Tarih (sağ üst)
    tarih = datetime.now().strftime("%d.%m.%Y %H:%M")
    y_right = H - 20*mm
    c.drawRightString(W - 20*mm, y_right, f"{tr('rpr_tarih')}: {tarih}")
    y_right -= 10
    c.drawRightString(W - 20*mm, y_right, f"{tr('rpr_proje')}: {proje_ismi}")
    if firma_ismi:
        y_right -= 10
        c.drawRightString(W - 20*mm, y_right, f"{tr('rpr_firma')}: {firma_ismi}")

    # Başlık (ana başlık - Türkçe karaktersiz, ASCII-safe)
    baslik_ascii = baslik_text.replace("İ", "I").replace("Ş", "S").replace("Ğ", "G").replace("Ü", "U").replace("Ö", "O").replace("Ç", "C")
    c.setFillColor(colors.HexColor("#56c8f5"))
    c.setFont("Helvetica-Bold", 12)
    c.drawString(20*mm, H - 110, baslik_ascii)


# ─────────────────────────────────────────────
#  1. OPERATÖR KESİM KARTI PDF
# ─────────────────────────────────────────────
def pdf_kesim_karti_olustur(tum_sonuclar: dict, stok_boylari: dict,
                            fire_payi: int, parcalar_data: list,
                            proje_bilgileri: dict, dosya_yolu: str,
                            min_fire: int = 0) -> bool:
    """
    Operatör kesim kartı PDF üretir.

    Her profil için:
    - Çubuk listesi (Op.No, kesimler, fire)
    - Görsel kesim şeması
    - Toplam istatistikler

    Döner: True (başarılı) / False (hata)
    """
    if not _PDF_AVAILABLE:
        _log().error("PDF kesim kartı hatası: reportlab paketi eksik. Kurmak için: pip install reportlab")
        return False

    _log().info(f"PDF kesim kartı oluşturuluyor: {dosya_yolu}")

    try:
        # Canvas oluştur
        c = canvas.Canvas(dosya_yolu, pagesize=A4)
        W, H = A4

        # Her profil için sayfa
        for profil_idx, (profil, sonuc_listesi) in enumerate(tum_sonuclar.items()):
            if profil_idx > 0:
                c.showPage()

            # Başlık
            pdf_baslik_ciz(c, proje_bilgileri, f"KESIM KARTI - {profil}")

            # İçerik başlangıç y pozisyonu
            y = H - 120

            # Profil bilgileri
            stok_boyu = stok_boylari.get(profil, 6000)
            toplam_cubuk = len(sonuc_listesi)

            c.setFillColor(colors.black)
            c.setFont("Helvetica-Bold", 10)
            c.drawString(20*mm, y, f"{tr('xls_profil')}: {profil}")
            c.drawString(100*mm, y, f"{tr('xls_stok_boyu')}: {stok_boyu} mm")
            c.drawString(150*mm, y, f"{tr('rpr_toplam_cubuk')}: {toplam_cubuk}")
            y -= 20

            # Fire payi bilgisi
            c.setFont("Helvetica", 8)
            c.setFillColor(colors.HexColor("#666666"))
            c.drawString(20*mm, y, f"{tr('rpr_testere_payi')}: {fire_payi} mm | {tr('rpr_min_fire')}: {min_fire} mm")
            y -= 25

            # Çubukları grupla (aynı kesim düzenine sahip çubuklar)
            gruplar = _cubuk_gruplari_olustur(sonuc_listesi)

            # Operatör numarası counter
            op_no = 1

            for grup_idx, (adet, ornek_cubuk) in enumerate(gruplar):
                if y < 150:  # Sayfa dolu, yeni sayfa
                    c.showPage()
                    pdf_baslik_ciz(c, proje_bilgileri, f"KESIM KARTI - {profil} (devam)")
                    y = H - 120

                # Grup başlığı
                c.setFillColor(colors.HexColor("#1e90d4"))
                c.setFont("Helvetica-Bold", 9)
                c.drawString(20*mm, y, f"Op.{op_no}")

                c.setFillColor(colors.black)
                
                # Kesimleri grupla (benzersiz uzunluklara göre)
                uzunluklar = sorted(list(set([kesim_uzunluk(k) for k in ornek_cubuk['kesimler']])), reverse=True)
                kesim_str_parcalari = [
                    f"{uz}mm×{len([x for x in ornek_cubuk['kesimler'] if kesim_uzunluk(x) == uz])}"
                    for uz in uzunluklar
                ]
                
                # Hizalama için Adet+Kesim başlığının pikselsel (mm bazlı) genişliği
                prefix_text = f"{tr('rpr_col_adet')}: {adet}x  |  {tr('xls_kesimler')}: "
                # Font satır 202'de setFont("Helvetica-Bold", 9) olarak ayarlanmıştı
                prefix_w = c.stringWidth(prefix_text, "Helvetica-Bold", 9)
                align_x_px = 35*mm + prefix_w
                
                # Çok uzun parçaları alt satıra bölen Word Wrap algoritması (stringWidth ile pikselsel hesap)
                lines = []
                current_line = []
                current_w = prefix_w
                # "Fire" metnine çapmamak için maksimum yanyana çizim limiti (Point = mm * 2.83)
                max_w_pt = 110 * mm 
                
                for p in kesim_str_parcalari:
                    s_add = (" + " + p) if current_line else p
                    w_add = c.stringWidth(s_add, "Helvetica-Bold", 9)
                    
                    if current_w + w_add > max_w_pt and current_line:
                        lines.append(" + ".join(current_line))
                        current_line = [p]
                        current_w = prefix_w + c.stringWidth(p, "Helvetica-Bold", 9)
                    else:
                        current_line.append(p)
                        current_w += w_add
                
                if current_line:
                    lines.append(" + ".join(current_line))
                
                # İlk satır (Adet + Fire verisiyle beraber)
                first_line_text = lines[0] if lines else "Yok"
                c.drawString(35*mm, y, f"{prefix_text}{first_line_text}")
                c.drawRightString(W - 20*mm, y, f"{tr('rpr_col_fire')}: {ornek_cubuk['fire']} mm  ({ornek_cubuk['verimlilik']}%)")
                
                # Varsa sığmayan ekstra parçalar alt alta (ve 'Kesim:' bitişiyle milimetrik hizalı) yazılır
                for extra_line in lines[1:]:
                    if y < 70:
                        c.showPage()
                        pdf_baslik_ciz(c, proje_bilgileri, f"KESIM KARTI - {profil} (devam)")
                        y = H - 120
                        c.setFont("Helvetica-Bold", 9)
                        c.setFillColor(colors.black)
                    y -= 12
                    c.drawString(align_x_px, y, f"+ {extra_line}")
                    
                y -= 15 # Madde imleri (bullet points) için standart geçiş boşluğu

                # Kesim detayları
                c.setFont("Helvetica", 8)
                c.setFillColor(colors.HexColor("#444444"))
                for kesim in ornek_cubuk['kesimler']:
                    kesim_uz = kesim_uzunluk(kesim)
                    poz = kesim_poz(kesim)
                    if y < 70:
                        c.showPage()
                        pdf_baslik_ciz(c, proje_bilgileri, f"KESIM KARTI - {profil} (devam)")
                        y = H - 120
                        c.setFont("Helvetica", 8)
                        c.setFillColor(colors.HexColor("#444444"))
                    c.drawString(40*mm, y, f"• {kesim_uz} mm  (Poz: {poz})")
                    y -= 12

                y -= 8
                op_no += 1

            # Alt bilgi: toplam metrikler
            y = 50
            c.setStrokeColor(colors.HexColor("#1e90d4"))
            c.setLineWidth(1)
            c.line(20*mm, y + 5, W - 20*mm, y + 5)

            toplam_kullanilan = sum(cb['kullanilan'] for cb in sonuc_listesi)
            toplam_fire = sum(cb['fire'] for cb in sonuc_listesi)
            ort_verimlilik = round(sum(cb['verimlilik'] for cb in sonuc_listesi) / len(sonuc_listesi), 1)

            c.setFont("Helvetica-Bold", 9)
            c.setFillColor(colors.black)
            c.drawString(20*mm, y - 10, f"{tr('rpr_ozet').upper()}:")
            c.drawString(50*mm, y - 10, f"{tr('rpr_cubuk').capitalize()}: {toplam_cubuk}")
            c.drawString(90*mm, y - 10, f"{tr('rpr_col_kull')}: {toplam_kullanilan} mm")
            c.drawString(130*mm, y - 10, f"{tr('rpr_col_fire')}: {toplam_fire} mm")
            c.drawRightString(W - 20*mm, y - 10, f"{tr('rpr_ort_verimlilik')}: {ort_verimlilik}%")

        # QR kod (son sayfaya)
        try:
            qr_buf = qr_kod_olustur(proje_bilgileri)
            qr_img = Image(qr_buf, width=30*mm, height=30*mm)
            c.drawImage(qr_img, W - 50*mm, 20*mm, width=30*mm, height=30*mm)
        except Exception as e:
            _log().warning(f"QR kod oluşturulamadı: {e}")

        c.save()
        _log().info(f"PDF kesim kartı oluşturuldu: {dosya_yolu}")
        return True

    except Exception as e:
        _log().error(f"PDF kesim kartı hatası: {e}")
        return False


def _cubuk_gruplari_olustur(sonuc_listesi: list) -> list:
    """
    Aynı kesim düzenine sahip çubukları gruplar.
    Döner: [(adet, ornek_cubuk), ...]
    Verimlilikten yüksekten düşüğe sıralı.
    """
    grp = {}
    for cb in sonuc_listesi:
        anahtar = (cb.get("stok_boyu", 6000),
                   tuple(sorted(cb["kesimler"], key=lambda x: -kesim_uzunluk(x))))
        grp.setdefault(anahtar, []).append(cb)

    return sorted(
        [(len(v), v[0]) for v in grp.values()],
        key=lambda x: -x[1]['verimlilik']  # Verimlilik yüksek → düşük
    )


# ─────────────────────────────────────────────
#  2. MALZEME LİSTESİ PDF
# ─────────────────────────────────────────────
def pdf_malzeme_listesi_olustur(tum_sonuclar: dict, stok_boylari: dict,
                                 parcalar_data: list, stok_data: list,
                                 proje_bilgileri: dict, dosya_yolu: str) -> bool:
    """
    Malzeme sipariş listesi PDF üretir.

    İçerik:
    - Profil bazlı malzeme ihtiyacı
    - kg/m, toplam kg
    - Toplam maliyet (fiyat varsa)
    - Stok durumu karşılaştırması

    Döner: True/False
    """
    if not _PDF_AVAILABLE:
        _log().error("PDF malzeme listesi hatası: reportlab paketi eksik. Kurmak için: pip install reportlab")
        return False

    _log().info(f"PDF malzeme listesi oluşturuluyor: {dosya_yolu}")

    try:
        c = canvas.Canvas(dosya_yolu, pagesize=A4)
        W, H = A4

        pdf_baslik_ciz(c, proje_bilgileri, "MALZEME LISTESI")

        y = H - 120

        # Tablo başlıkları
        c.setFont("Helvetica-Bold", 9)
        c.setFillColor(colors.HexColor("#1e90d4"))

        headers = [tr("xls_profil"), tr("xls_stok_boyu"), tr("xls_adet"),
                   "Toplam (m)", "kg/m", "Toplam (kg)",
                   tr("rpr_col_adet"), tr("rpr_col_adet")]
        x_pos = [20, 55, 78, 95, 120, 140, 165]

        for i, h in enumerate(headers[:-1]):
            c.drawString(x_pos[i] * mm, y, h)
        c.drawRightString((W - 20*mm), y, headers[-1])

        y -= 15

        # Çizgi
        c.setStrokeColor(colors.HexColor("#1e90d4"))
        c.setLineWidth(0.5)
        c.line(20*mm, y + 2, W - 20*mm, y + 2)
        y -= 8

        # Her profil için satır
        c.setFont("Helvetica", 8)
        c.setFillColor(colors.black)

        toplam_kg = 0
        toplam_maliyet = 0

        for profil, sonuc_listesi in tum_sonuclar.items():
            if y < 100:
                c.showPage()
                pdf_baslik_ciz(c, proje_bilgileri, "MALZEME LISTESI (devam)")
                y = H - 120

            stok_boyu = stok_boylari.get(profil, 6000)
            adet = len(sonuc_listesi)
            toplam_m = round((stok_boyu * adet) / 1000, 2)

            kg_m = get_kg_m(profil)
            kg = round(toplam_m * kg_m, 2) if kg_m > 0 else 0
            toplam_kg += kg

            # Stokta kaç adet var?
            stokta = sum(s['adet'] for s in stok_data if s.get('cinsi') == profil)
            siparis = max(0, adet - stokta)

            # Fiyat (stok verisinden)
            fiyat_kg = next((s.get('fiyat', 0) for s in stok_data if s.get('cinsi') == profil), 0)
            maliyet = kg * fiyat_kg if fiyat_kg > 0 else 0
            toplam_maliyet += maliyet

            # Satır çiz
            c.drawString(x_pos[0]*mm, y, profil)
            c.drawString(x_pos[1]*mm, y, f"{stok_boyu}")
            c.drawString(x_pos[2]*mm, y, f"{adet}")
            c.drawString(x_pos[3]*mm, y, f"{toplam_m}")
            c.drawString(x_pos[4]*mm, y, f"{kg_m}")
            c.drawString(x_pos[5]*mm, y, f"{kg}")

            # Stokta yeşil/kırmızı
            if siparis == 0:
                c.setFillColor(colors.green)
                c.drawString(x_pos[6]*mm, y, f"✓ {stokta}")
            else:
                c.setFillColor(colors.red)
                c.drawString(x_pos[6]*mm, y, f"✕ {stokta}")

            c.setFillColor(colors.black)
            c.drawRightString(W - 20*mm, y, f"{siparis}" if siparis > 0 else "—")

            y -= 12

        # Toplam satırı
        y -= 10
        c.setStrokeColor(colors.black)
        c.setLineWidth(1)
        c.line(20*mm, y + 5, W - 20*mm, y + 5)

        c.setFont("Helvetica-Bold", 9)
        c.drawString(20*mm, y - 10, f"{tr('rpr_ozet').upper()}:")
        c.drawString(160*mm, y - 10, f"{round(toplam_kg, 2)} kg")

        if toplam_maliyet > 0:
            c.drawRightString(W - 20*mm, y - 10, f"{tr('rpr_col_maliyet')}: {round(toplam_maliyet, 2)} ₺")

        # QR kod
        try:
            qr_buf = qr_kod_olustur(proje_bilgileri)
            c.drawImage(qr_buf, W - 50*mm, 20*mm, width=30*mm, height=30*mm)
        except Exception:
            pass

        c.save()
        _log().info(f"PDF malzeme listesi oluşturuldu: {dosya_yolu}")
        return True

    except Exception as e:
        _log().error(f"PDF malzeme listesi hatası: {e}")
        return False


# ─────────────────────────────────────────────
#  3. TEK PROFİL KESİM PLANI PDF (Görsel)
# ─────────────────────────────────────────────
def pdf_gorsel_kesim_plani(profil: str, sonuc_listesi: list,
                           stok_boyu: int, proje_bilgileri: dict,
                           dosya_yolu: str) -> bool:
    """
    Tek profil için görsel kesim planı PDF.
    Renkli bloklar ile her çubuğu gösterir.

    NOT: Cetvel en uzun stok boyuna göre normalize edilir.

    Döner: True/False
    """
    if not _PDF_AVAILABLE:
        _log().error("PDF görsel plan hatası: reportlab paketi eksik. Kurmak için: pip install reportlab")
        return False

    _log().info(f"PDF görsel plan oluşturuluyor: {dosya_yolu}")

    try:
        c = canvas.Canvas(dosya_yolu, pagesize=A4)
        W, H = A4

        pdf_baslik_ciz(c, proje_bilgileri, f"GORSEL KESIM PLANI - {profil}")

        y = H - 120  # Header 100mm olduğu için daha aşağıdan başla

        # EN UZUN STOK BOYUNU BUL (tüm çubuklar arasında)
        max_stok_boyu = max(cb.get("stok_boyu", stok_boyu) for cb in sonuc_listesi) if sonuc_listesi else stok_boyu

        # Renk paleti
        poz_renkler = [
            "#2d7dd2", "#43a87a", "#e0852a", "#9b59b6", "#e05252",
            "#1abc9c", "#f39c12", "#2980b9", "#8e44ad", "#27ae60"
        ]

        # Tüm pozları topla
        tum_pozlar = []
        for cb in sonuc_listesi:
            for kesim in cb.get("kesimler", []):
                pz = kesim_poz(kesim)
                if pz not in tum_pozlar:
                    tum_pozlar.append(pz)

        poz_renk_map = {pz: poz_renkler[i % len(poz_renkler)] for i, pz in enumerate(tum_pozlar)}

        # Renk lejantı
        c.setFont("Helvetica-Bold", 8)
        c.drawString(20*mm, y, "Lejant:")
        y -= 12

        c.setFont("Helvetica", 7)
        for i, pz in enumerate(tum_pozlar[:10]):  # Max 10 poz göster
            if i > 0 and i % 5 == 0:
                y -= 10
            renk = poz_renk_map[pz]
            c.setFillColor(colors.HexColor(renk))
            c.rect((20 + (i % 5) * 30)*mm, y - 2, 3*mm, 3*mm, fill=True, stroke=False)
            c.setFillColor(colors.black)
            c.drawString((24 + (i % 5) * 30)*mm, y, pz)

        y -= 20

        # CETVEL ÇİZ (en uzun stok boyuna göre)
        cetvel_x = 30  # mm
        cetvel_w = 150  # mm
        cetvel_y = y - 5

        c.setStrokeColor(colors.HexColor("#666666"))
        c.setLineWidth(1)
        c.line(cetvel_x*mm, cetvel_y, (cetvel_x + cetvel_w)*mm, cetvel_y)

        # Cetvel işaretleri (her 1000mm'de bir)
        c.setFont("Helvetica", 6)
        c.setFillColor(colors.HexColor("#666666"))
        adim = 1000  # Her 1000mm'de işaret
        num_marks = int(max_stok_boyu / adim) + 1

        for i in range(num_marks):
            pos_mm = (i * adim / max_stok_boyu) * cetvel_w
            # Dikey çizgi
            c.line((cetvel_x + pos_mm)*mm, cetvel_y, (cetvel_x + pos_mm)*mm, cetvel_y - 3)
            # Etiket
            c.drawCentredString((cetvel_x + pos_mm)*mm, cetvel_y - 8, f"{i * adim}")

        # "mm" etiketi (sağ uçta)
        c.drawString((cetvel_x + cetvel_w + 2)*mm, cetvel_y - 2, "mm")

        y -= 30

        # Her çubuk için blok çiz
        cubuk_h = 8  # Çubuk yüksekliği (mm)
        cubuk_w = 150  # Çubuk genişliği (mm) - EN UZUN stok boyunu temsil eder

        for idx, cb in enumerate(sonuc_listesi[:20]):  # Max 20 çubuk
            if y < 80:  # Sayfa sonu kontrolü
                c.showPage()
                pdf_baslik_ciz(c, proje_bilgileri, f"GORSEL KESIM PLANI - {profil} (devam)")
                y = H - 120

                # Yeni sayfada da cetvel çiz
                cetvel_y = y - 5
                c.setStrokeColor(colors.HexColor("#666666"))
                c.setLineWidth(1)
                c.line(cetvel_x*mm, cetvel_y, (cetvel_x + cetvel_w)*mm, cetvel_y)

                c.setFont("Helvetica", 6)
                c.setFillColor(colors.HexColor("#666666"))
                for i in range(num_marks):
                    pos_mm = (i * adim / max_stok_boyu) * cetvel_w
                    c.line((cetvel_x + pos_mm)*mm, cetvel_y, (cetvel_x + pos_mm)*mm, cetvel_y - 3)
                    c.drawCentredString((cetvel_x + pos_mm)*mm, cetvel_y - 8, f"{i * adim}")
                c.drawString((cetvel_x + cetvel_w + 2)*mm, cetvel_y - 2, "mm")
                y -= 30

            # Çubuk numarası ve stok boyu bilgisi
            cubuk_stok_boyu = cb.get("stok_boyu", max_stok_boyu)
            c.setFont("Helvetica", 7)
            c.setFillColor(colors.black)
            c.drawString(20*mm, y, f"#{idx + 1}")

            # Stok boyu farklıysa göster
            if cubuk_stok_boyu != max_stok_boyu:
                c.setFont("Helvetica", 6)
                c.setFillColor(colors.HexColor("#666666"))
                c.drawString(20*mm, y - 6, f"{cubuk_stok_boyu}mm")

            # Çubuk genişliği bu çubuğun stok boyuna göre normalize edilir
            bu_cubuk_w = (cubuk_stok_boyu / max_stok_boyu) * cubuk_w

            # Çubuk çerçevesi (normalize edilmiş genişlikte)
            c.setStrokeColor(colors.HexColor("#cccccc"))
            c.setLineWidth(0.5)
            c.rect(30*mm, y - (cubuk_h * mm), bu_cubuk_w*mm, cubuk_h*mm, fill=False, stroke=True)

            # Kesim bloklarını çiz
            x_offset = 30  # mm
            for kesim in cb.get("kesimler", []):
                kesim_uz = kesim_uzunluk(kesim)
                poz = kesim_poz(kesim)
                # Normalize edilmiş genişlik (max_stok_boyu'na göre)
                blok_w = (kesim_uz / max_stok_boyu) * cubuk_w
                renk = poz_renk_map.get(poz, "#cccccc")

                c.setFillColor(colors.HexColor(renk))
                c.rect(x_offset*mm, y - (cubuk_h * mm), blok_w*mm, cubuk_h*mm, fill=True, stroke=True)

                # Uzunluk etiketi
                if blok_w > 8:  # Sadece yeterince genişse
                    c.setFillColor(colors.white)
                    c.setFont("Helvetica-Bold", 6)
                    c.drawCentredString((x_offset + blok_w/2)*mm, y - (cubuk_h * mm)/2 - 2, f"{kesim_uz}")

                x_offset += blok_w

            # Fire alanı (kırmızı)
            fire = cb.get("fire", 0)
            if fire > 0:
                fire_w = (fire / max_stok_boyu) * cubuk_w
                c.setFillColor(colors.HexColor("#e05252"))
                c.rect(x_offset*mm, y - (cubuk_h * mm), fire_w*mm, cubuk_h*mm, fill=True, stroke=True)

            # Verimlilik bilgisi (sağda)
            c.setFillColor(colors.black)
            c.setFont("Helvetica", 7)
            c.drawString((30 + cubuk_w + 5)*mm, y - (cubuk_h * mm)/2, f"{cb.get('verimlilik', 0)}%")

            y -= ((cubuk_h * mm) + 20)

        c.save()
        _log().info(f"PDF görsel plan oluşturuldu: {dosya_yolu}")
        return True

    except Exception as e:
        _log().error(f"PDF görsel plan hatası: {e}")
        return False
