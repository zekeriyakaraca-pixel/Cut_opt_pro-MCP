"""
Veri Modelleri - CutOpt Pro
============================

Tüm veri yapılarını merkezi olarak tanımlar.
Dataclass kullanarak type safety ve otomatik validation sağlar.

Kullanım:
    from backend.core.data.models import StokItem, ParcaItem, ProjeData

    # Stok oluştur
    stok = StokItem(
        cinsi="IPE200",
        stok_boyu=6000,
        adet=10,
        kalite="S235JR",
        fiyat_m=45.50
    )

    # Parça oluştur
    parca = ParcaItem(
        cinsi="IPE200",
        poz="A1",
        uzunluk=2500,
        adet=8
    )

    # Tüm proje verisi
    proje = ProjeData.from_dict(json_data)
    json_data = proje.to_dict()
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import List, Tuple, Optional, Dict, Any


@dataclass
class StokItem:
    """
    Stok kaydı veri modeli.

    Attributes:
        cinsi: Profil cinsi (örn: IPE200, SHS80x80x8, HEA300)
        stok_boyu: Stok boyu mm cinsinden
        adet: Stokta bulunan adet
        kalite: Çelik kalitesi (S235JR, S355JR, vb.)
        tarih: Kayıt tarihi (dd.mm.yyyy)
        notlar: Ek notlar
        fiyat_m: Metrelik fiyat (TL/m)

    Raises:
        ValueError: Geçersiz değerler için

    Examples:
        >>> stok = StokItem(cinsi="IPE200", stok_boyu=6000, adet=10)
        >>> stok.cinsi
        'IPE200'
        >>> stok.stok_boyu
        6000
    """

    cinsi: str
    stok_boyu: int
    adet: int
    kalite: str = "S235JR"
    tarih: str = field(default_factory=lambda: datetime.now().strftime("%d.%m.%Y"))
    notlar: str = ""
    fiyat_m: float = 0.0

    def __post_init__(self):
        """Veri doğrulama - nesne oluşturulduktan sonra çalışır."""
        # Profil cinsi kontrolü
        if not self.cinsi or not isinstance(self.cinsi, str):
            raise ValueError(f"Profil cinsi geçerli bir metin olmalı: {self.cinsi!r}")

        self.cinsi = self.cinsi.strip()
        if not self.cinsi:
            raise ValueError("Profil cinsi boş olamaz")

        # Stok boyu kontrolü
        if not isinstance(self.stok_boyu, (int, float)):
            raise ValueError(f"Stok boyu sayı olmalı: {self.stok_boyu!r}")

        self.stok_boyu = int(self.stok_boyu)

        if self.stok_boyu <= 0:
            raise ValueError(f"Stok boyu pozitif olmalı: {self.stok_boyu}")

        if self.stok_boyu > 20000:  # 20 metre makul üst sınır
            raise ValueError(f"Stok boyu çok büyük (>20m): {self.stok_boyu}")

        # Adet kontrolü
        if not isinstance(self.adet, (int, float)):
            raise ValueError(f"Adet sayı olmalı: {self.adet!r}")

        self.adet = int(self.adet)

        if self.adet < 0:
            raise ValueError(f"Adet negatif olamaz: {self.adet}")

        # Fiyat kontrolü
        if not isinstance(self.fiyat_m, (int, float)):
            raise ValueError(f"Fiyat sayı olmalı: {self.fiyat_m!r}")

        if self.fiyat_m < 0:
            raise ValueError(f"Fiyat negatif olamaz: {self.fiyat_m}")

        # Kalite temizleme
        self.kalite = str(self.kalite).strip() or "S235JR"
        self.notlar = str(self.notlar).strip()

    def to_dict(self) -> Dict[str, Any]:
        """StokItem'ı dict'e çevirir (JSON için)."""
        return asdict(self)


@dataclass
class ParcaItem:
    """
    Parça kaydı veri modeli.

    Attributes:
        cinsi: Profil cinsi (stok ile eşleşmeli)
        poz: Poz numarası (A1, B2, KT-12, vb.)
        uzunluk: Parça uzunluğu mm cinsinden
        adet: Kesilecek parça adedi
        kalite: Çelik kalitesi
        notlar: Ek notlar

    Raises:
        ValueError: Geçersiz değerler için

    Examples:
        >>> parca = ParcaItem(cinsi="IPE200", poz="A1", uzunluk=2500, adet=8)
        >>> parca.poz
        'A1'
    """

    cinsi: str
    poz: str
    uzunluk: int
    adet: int
    kalite: str = "S235JR"
    notlar: str = ""

    def __post_init__(self):
        """Veri doğrulama."""
        # Profil cinsi kontrolü
        if not self.cinsi or not isinstance(self.cinsi, str):
            raise ValueError(f"Profil cinsi geçerli bir metin olmalı: {self.cinsi!r}")

        self.cinsi = self.cinsi.strip()
        if not self.cinsi:
            raise ValueError("Profil cinsi boş olamaz")

        # Poz kontrolü
        if not self.poz or not isinstance(self.poz, str):
            raise ValueError(f"Poz numarası geçerli bir metin olmalı: {self.poz!r}")

        self.poz = str(self.poz).strip()
        if not self.poz:
            raise ValueError("Poz numarası boş olamaz")

        # Uzunluk kontrolü
        if not isinstance(self.uzunluk, (int, float)):
            raise ValueError(f"Uzunluk sayı olmalı: {self.uzunluk!r}")

        self.uzunluk = int(self.uzunluk)

        if self.uzunluk <= 0:
            raise ValueError(f"Uzunluk pozitif olmalı: {self.uzunluk}")

        if self.uzunluk > 20000:  # Makul üst sınır
            raise ValueError(f"Uzunluk çok büyük (>20m): {self.uzunluk}")

        # Adet kontrolü
        if not isinstance(self.adet, (int, float)):
            raise ValueError(f"Adet sayı olmalı: {self.adet!r}")

        self.adet = int(self.adet)

        if self.adet <= 0:
            raise ValueError(f"Adet pozitif olmalı: {self.adet}")

        # Kalite temizleme
        self.kalite = str(self.kalite).strip() or "S235JR"
        self.notlar = str(self.notlar).strip()

    def to_dict(self) -> Dict[str, Any]:
        """ParcaItem'ı dict'e çevirir."""
        return asdict(self)


@dataclass
class ProjeInfo:
    """
    Proje bilgileri veri modeli.

    Attributes:
        proje_ismi: Proje adı
        firma_ismi: Firma adı (opsiyonel)
        yuklenici_firma: Yüklenici firma adı (opsiyonel)
        hazirlayan: Hazırlayan kişi adı (opsiyonel)

    Examples:
        >>> proje = ProjeInfo(proje_ismi="Fabrika Çatı İşi", firma_ismi="ABC İnşaat")
        >>> proje.is_valid()
        True
    """

    proje_ismi: str = "Proje 1"
    firma_ismi: str = ""
    yuklenici_firma: str = ""
    hazirlayan: str = ""

    def __post_init__(self):
        """Değerleri temizle."""
        self.proje_ismi = str(self.proje_ismi).strip() or "Proje 1"
        self.firma_ismi = str(self.firma_ismi).strip()
        self.yuklenici_firma = str(self.yuklenici_firma).strip()
        self.hazirlayan = str(self.hazirlayan).strip()

    def is_valid(self) -> bool:
        """Proje bilgisi minimum gereksinimleri karşılıyor mu?"""
        return bool(self.proje_ismi.strip())

    def to_dict(self) -> Dict[str, Any]:
        """ProjeInfo'yu dict'e çevirir."""
        return asdict(self)


@dataclass
class Ayarlar:
    """
    Uygulama ayarları veri modeli.

    Attributes:
        fire_payi: Testere payı (mm) - her kesimde fire
        min_fire: Minimum kullanılabilir artık eşiği (mm)
                  Bu değerin altındaki fire "hurda" sayılır

    Raises:
        ValueError: Negatif değerler için

    Examples:
        >>> ayar = Ayarlar(fire_payi=3, min_fire=500)
        >>> ayar.fire_payi
        3
    """

    fire_payi: int = 3
    min_fire: int = 0

    def __post_init__(self):
        """Değer kontrolü."""
        if not isinstance(self.fire_payi, (int, float)):
            raise ValueError(f"Fire payı sayı olmalı: {self.fire_payi!r}")

        self.fire_payi = int(self.fire_payi)

        if self.fire_payi < 0:
            raise ValueError(f"Fire payı negatif olamaz: {self.fire_payi}")

        if self.fire_payi > 50:  # Makul üst sınır
            raise ValueError(f"Fire payı çok büyük (>50mm): {self.fire_payi}")

        if not isinstance(self.min_fire, (int, float)):
            raise ValueError(f"Min fire sayı olmalı: {self.min_fire!r}")

        self.min_fire = int(self.min_fire)

        if self.min_fire < 0:
            raise ValueError(f"Min fire negatif olamaz: {self.min_fire}")

    def to_dict(self) -> Dict[str, Any]:
        """Ayarlar'ı dict'e çevirir."""
        return asdict(self)


@dataclass
class KesimSonucu:
    """
    Tek çubuk kesim sonucu veri modeli.

    Attributes:
        cubuk_no: Çubuk numarası (1, 2, 3, ...)
        kesimler: Kesim listesi [(uzunluk_mm, poz), ...]
        kullanilan: Kullanılan toplam mm
        fire: Artık (fire) mm
        stok_boyu: Kullanılan stok boyu mm
        verimlilik: Verimlilik yüzdesi (0-100)
        kalite: Çelik kalitesi

    Raises:
        ValueError: Geçersiz değerler için

    Examples:
        >>> sonuc = KesimSonucu(
        ...     cubuk_no=1,
        ...     kesimler=[(2500, "A1"), (2400, "A2")],
        ...     kullanilan=4900,
        ...     fire=100,
        ...     stok_boyu=6000,
        ...     verimlilik=98.3
        ... )
        >>> sonuc.verimlilik
        98.3
    """

    cubuk_no: int
    kesimler: List[Tuple[int, str]]
    kullanilan: int
    fire: int
    stok_boyu: int
    verimlilik: float
    kalite: str = "S235JR"

    def __post_init__(self):
        """Veri doğrulama."""
        # Çubuk no kontrolü
        if not isinstance(self.cubuk_no, (int, float)):
            raise ValueError(f"Çubuk no sayı olmalı: {self.cubuk_no!r}")

        self.cubuk_no = int(self.cubuk_no)

        if self.cubuk_no <= 0:
            raise ValueError(f"Çubuk no pozitif olmalı: {self.cubuk_no}")

        # Kesimler kontrolü
        if not isinstance(self.kesimler, list):
            raise ValueError(f"Kesimler liste olmalı: {type(self.kesimler)}")

        # Verimlilik kontrolü
        if not isinstance(self.verimlilik, (int, float)):
            raise ValueError(f"Verimlilik sayı olmalı: {self.verimlilik!r}")

        if not 0 <= self.verimlilik <= 100:
            raise ValueError(f"Verimlilik 0-100 arası olmalı: {self.verimlilik}")

        # Kalite temizleme
        self.kalite = str(self.kalite).strip() or "S235JR"

    def to_dict(self) -> Dict[str, Any]:
        """KesimSonucu'nu dict'e çevirir."""
        return asdict(self)


@dataclass
class ProjeData:
    """
    Tüm proje verisi - kök veri yapısı.

    JSON dosyasındaki tüm veriyi temsil eder.

    Attributes:
        stok: Stok kayıtları listesi
        parcalar: Parça kayıtları listesi
        ayarlar: Uygulama ayarları
        proje: Proje bilgileri

    Methods:
        from_dict: JSON dict'ten ProjeData oluşturur
        to_dict: ProjeData'yı JSON dict'e çevirir

    Examples:
        >>> # JSON'dan yükle
        >>> data = ProjeData.from_dict(json_data)
        >>>
        >>> # Stok ekle
        >>> data.stok.append(StokItem(cinsi="IPE200", stok_boyu=6000, adet=10))
        >>>
        >>> # JSON'a çevir
        >>> json_data = data.to_dict()
    """

    stok: List[StokItem] = field(default_factory=list)
    parcalar: List[ParcaItem] = field(default_factory=list)
    ayarlar: Ayarlar = field(default_factory=Ayarlar)
    proje: ProjeInfo = field(default_factory=ProjeInfo)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ProjeData':
        """
        JSON dict'ten ProjeData oluşturur.

        Args:
            data: JSON dict {
                "stok": [...],
                "parcalar": [...],
                "ayarlar": {...},
                "proje": {...}
            }

        Returns:
            ProjeData instance

        Raises:
            ValueError: Geçersiz veri yapısı için

        Examples:
            >>> data_dict = {
            ...     "stok": [{"cinsi": "IPE200", "stok_boyu": 6000, "adet": 10}],
            ...     "parcalar": [],
            ...     "ayarlar": {"fire_payi": 3},
            ...     "proje": {"proje_ismi": "Test"}
            ... }
            >>> proje = ProjeData.from_dict(data_dict)
            >>> len(proje.stok)
            1
        """
        if not isinstance(data, dict):
            raise ValueError(f"Veri dict olmalı, değil: {type(data)}")

        # Stok listesini parse et
        stok_list = []
        for s_data in data.get("stok", []):
            try:
                stok_list.append(StokItem(**s_data))
            except TypeError as e:
                raise ValueError(f"Stok verisi hatalı: {e}") from e

        # Parça listesini parse et
        parca_list = []
        for p_data in data.get("parcalar", []):
            try:
                parca_list.append(ParcaItem(**p_data))
            except TypeError as e:
                raise ValueError(f"Parça verisi hatalı: {e}") from e

        # Ayarları parse et
        ayarlar_data = data.get("ayarlar", {})
        if not isinstance(ayarlar_data, dict):
            ayarlar_data = {}
        ayarlar = Ayarlar(**ayarlar_data)

        # Proje bilgilerini parse et
        proje_data = data.get("proje", {})
        if not isinstance(proje_data, dict):
            proje_data = {}
        proje = ProjeInfo(**proje_data)

        return cls(
            stok=stok_list,
            parcalar=parca_list,
            ayarlar=ayarlar,
            proje=proje
        )

    def to_dict(self) -> Dict[str, Any]:
        """
        ProjeData'yı JSON dict'e çevirir.

        Returns:
            JSON-serializable dict

        Examples:
            >>> proje = ProjeData()
            >>> data = proje.to_dict()
            >>> "stok" in data
            True
        """
        return {
            "stok": [s.to_dict() for s in self.stok],
            "parcalar": [p.to_dict() for p in self.parcalar],
            "ayarlar": self.ayarlar.to_dict(),
            "proje": self.proje.to_dict()
        }

    def stok_summary(self) -> str:
        """Stok özeti döner (debug için)."""
        return f"Stok: {len(self.stok)} kayıt, Parça: {len(self.parcalar)} kayıt"
