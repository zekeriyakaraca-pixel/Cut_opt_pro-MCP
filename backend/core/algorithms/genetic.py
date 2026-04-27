"""Genetic Algorithm - algoritma.py'den wrapper"""
from backend.algoritma import _ga_coz

def genetic_algorithm_solve(flat, stok_boyu, fire_payi, pop_boyut=None, nesil=500, sure_siniri=4.0):
    """GA ile çözer. Wrapper for now."""
    return _ga_coz(flat, stok_boyu, fire_payi, pop_boyut, nesil, sure_siniri)
