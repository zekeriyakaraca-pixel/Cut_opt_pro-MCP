"""
İş Mantığı Katmanı - Business Logic Layer

Bu modül, uygulama iş mantığını içerir ve veri katmanı ile
algoritma katmanını koordine eder.

Service Pattern:
- Yüksek seviye iş mantığı
- Birden fazla repository/modül koordinasyonu
- Transaction yönetimi
- İş kuralları uygulaması

Exports:
    - project_service: Proje yönetimi servisi
    - stock_service: Stok yönetimi servisi
    - optimization_service: Optimizasyon servisi
"""

from .project_service import ProjectService
from .stock_service import StockService
from .optimization_service import OptimizationService

__version__ = "2.0.0-faz3"
__all__ = [
    "ProjectService",
    "StockService",
    "OptimizationService",
]
