"""
QR Kod Üretim Modülü - CutOpt Pro
==================================

Proje bilgilerinden QR kod oluşturur.
PDF raporlarına ve belgelere eklenir.

Kullanım:
    from backend.utils.qr_generator import generate_qr_code

    proje_bilgileri = {
        "proje_ismi": "Fabrika Çatı İşi",
        "firma_ismi": "ABC İnşaat",
        "hazirlayan": "Ahmet Yılmaz"
    }

    qr_buffer = generate_qr_code(proje_bilgileri)

    # ReportLab ile kullan
    from reportlab.platypus import Image
    qr_img = Image(qr_buffer, width=30*mm, height=30*mm)

Bağımlılıklar:
    - qrcode
    - pillow (qrcode için gerekli)
"""

import io
from typing import Dict, Optional
import qrcode
from qrcode.constants import ERROR_CORRECT_L, ERROR_CORRECT_M, ERROR_CORRECT_H


def generate_qr_code(
    proje_bilgileri: Dict[str, str],
    *,
    error_correction: int = ERROR_CORRECT_L,
    box_size: int = 10,
    border: int = 2
) -> io.BytesIO:
    """
    Proje bilgilerinden QR kod oluşturur.

    Args:
        proje_bilgileri: {
            "proje_ismi": str (zorunlu),
            "firma_ismi": str (opsiyonel),
            "hazirlayan": str (opsiyonel),
            "yuklenici_firma": str (opsiyonel)
        }
        error_correction: QR kod hata düzeltme seviyesi
            - ERROR_CORRECT_L: ~7% düzeltme
            - ERROR_CORRECT_M: ~15% düzeltme
            - ERROR_CORRECT_H: ~30% düzeltme
        box_size: Her kutu piksel boyutu
        border: Kenar boşluğu (kutu sayısı cinsinden)

    Returns:
        BytesIO - PNG formatında QR kod

    Raises:
        ValueError: Proje ismi boşsa
        ImportError: qrcode veya PIL eksikse

    Examples:
        >>> proje = {"proje_ismi": "Test Projesi"}
        >>> qr_buf = generate_qr_code(proje)
        >>> qr_buf.tell()  # Buffer pozisyonu 0 olmalı
        0
        >>> len(qr_buf.getvalue()) > 0  # Veri var mı?
        True
    """
    # Proje ismi kontrolü
    proje_ismi = proje_bilgileri.get("proje_ismi", "").strip()
    if not proje_ismi:
        raise ValueError("Proje ismi boş olamaz (QR kod oluşturulamaz)")

    # Opsiyonel alanlar
    firma_ismi = proje_bilgileri.get("firma_ismi", "").strip()
    hazirlayan = proje_bilgileri.get("hazirlayan", "").strip()
    yuklenici = proje_bilgileri.get("yuklenici_firma", "").strip()

    # QR veri metnini oluştur
    qr_data = f"CutOpt Pro - {proje_ismi}"

    if firma_ismi:
        qr_data += f"\nFirma: {firma_ismi}"

    if yuklenici:
        qr_data += f"\nYüklenici: {yuklenici}"

    if hazirlayan:
        qr_data += f"\nHazırlayan: {hazirlayan}"

    # QR kod oluştur
    qr = qrcode.QRCode(
        version=1,  # Otomatik boyutlandırma (None yerine 1)
        error_correction=error_correction,
        box_size=box_size,
        border=border
    )

    qr.add_data(qr_data)
    qr.make(fit=True)  # Veri boyutuna göre ayarla

    # PIL Image oluştur
    img = qr.make_image(fill_color="black", back_color="white")

    # PIL Image → BytesIO (PNG)
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)  # İmleci başa al

    return buffer


def generate_qr_code_from_dict(
    data_dict: Dict[str, any],
    *,
    keys: Optional[Dict[str, str]] = None
) -> io.BytesIO:
    """
    Genel dict'ten QR kod oluşturur (özel anahtar eşlemeleri ile).

    Args:
        data_dict: Veri sözlüğü
        keys: Anahtar eşlemeleri {
            "proje_key": "proje_ismi",  # data_dict'teki key
            "firma_key": "firma_ismi",
            ...
        }

    Returns:
        BytesIO - PNG formatında QR kod

    Examples:
        >>> data = {"project_name": "Test", "company": "ABC"}
        >>> keys = {"proje_key": "project_name", "firma_key": "company"}
        >>> qr_buf = generate_qr_code_from_dict(data, keys=keys)
        >>> len(qr_buf.getvalue()) > 0
        True
    """
    if keys is None:
        keys = {
            "proje_key": "proje_ismi",
            "firma_key": "firma_ismi",
            "hazirlayan_key": "hazirlayan",
            "yuklenici_key": "yuklenici_firma"
        }

    # Proje bilgilerini map et
    proje_bilgileri = {
        "proje_ismi": data_dict.get(keys.get("proje_key", "proje_ismi"), ""),
        "firma_ismi": data_dict.get(keys.get("firma_key", "firma_ismi"), ""),
        "hazirlayan": data_dict.get(keys.get("hazirlayan_key", "hazirlayan"), ""),
        "yuklenici_firma": data_dict.get(keys.get("yuklenici_key", "yuklenici_firma"), "")
    }

    return generate_qr_code(proje_bilgileri)


def validate_qr_generation(proje_bilgileri: Dict[str, str]) -> bool:
    """
    QR kod oluşturulabilir mi kontrol eder (veri valid mi?).

    Args:
        proje_bilgileri: Proje bilgi dict'i

    Returns:
        True ise QR kod oluşturulabilir

    Examples:
        >>> validate_qr_generation({"proje_ismi": "Test"})
        True
        >>> validate_qr_generation({})
        False
    """
    return bool(proje_bilgileri.get("proje_ismi", "").strip())
