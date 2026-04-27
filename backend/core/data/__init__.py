"""
Veri katmanı - Models, Validators ve Repository

Exports:
    - models: Tüm veri sınıfları (dataclasses)
    - validators: Veri doğrulama fonksiyonları
    - repository: Veri erişim katmanı (Repository Pattern)
"""

from .models import (
    StokItem,
    ParcaItem,
    ProjeInfo,
    Ayarlar,
    KesimSonucu,
    ProjeData
)

from .validators import (
    validate_stok,
    validate_parca,
    validate_proje_data
)

from .repository import (
    DataRepository,
    create_repository
)

__all__ = [
    # Models
    "StokItem",
    "ParcaItem",
    "ProjeInfo",
    "Ayarlar",
    "KesimSonucu",
    "ProjeData",
    # Validators
    "validate_stok",
    "validate_parca",
    "validate_proje_data",
    # Repository
    "DataRepository",
    "create_repository",
]
