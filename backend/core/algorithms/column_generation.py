"""Column Generation + LP Solver - algoritma.py'den wrapper"""
from backend.algoritma import _cg_coz

def column_generation_solve(tipler, talepler, stok_boyu, fire_payi, sure_siniri=8.0):
    """CG/LP ile çözer. Wrapper for now."""
    return _cg_coz(tipler, talepler, stok_boyu, fire_payi, sure_siniri)
