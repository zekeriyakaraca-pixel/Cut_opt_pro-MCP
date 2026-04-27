"""
Optimizasyon Algoritmaları - CutOpt Pro
========================================

1D Cutting Stock Problem için 4 farklı algoritma:
- Greedy (FFD/BFD/WFD + 2-opt)
- Column Generation (LP tabanlı)
- Genetic Algorithm
- Branch & Bound

Kullanım:
    from backend.core.algorithms import optimize_kesim

    sonuc = optimize_kesim(
        parcalar=[(uzunluk, adet, poz), ...],
        stok_boyu=6000,
        fire_payi=3
    )
"""

from .optimizer import optimize_kesim
from .greedy import greedy_solve
from .column_generation import column_generation_solve
from .genetic import genetic_algorithm_solve
from .branch_bound import branch_and_bound_solve

__all__ = [
    "optimize_kesim",
    "greedy_solve",
    "column_generation_solve",
    "genetic_algorithm_solve",
    "branch_and_bound_solve",
]

__version__ = "2.0.0-faz2"
