"""Branch & Bound - algoritma.py'den wrapper"""
from backend.algoritma import _bb_coz

def branch_and_bound_solve(flat, stok_boyu, fire_payi, sure_siniri=5.0):
    """B&B ile çözer. Wrapper for now."""
    return _bb_coz(flat, stok_boyu, fire_payi, sure_siniri)
