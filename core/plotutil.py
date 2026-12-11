"""Utilitas kecil bersama untuk grafik pada kalkulator limit dan turunan."""

from __future__ import annotations

from typing import Optional, Tuple

import sympy as sp


def centered_range(point: Optional[sp.Expr]) -> Optional[Tuple[float, float]]:
    """Rentang sumbu-x awal yang berpusat di titik ``point`` (atau menuju ±∞).

    Mengembalikan None bila tidak ada titik, sehingga pemanggil memakai rentang bawaan.
    """
    if point is None:
        return None
    if point == sp.oo:
        return -2.0, 20.0
    if point == -sp.oo:
        return -20.0, 2.0
    a = float(point.evalf())
    return round(a - 6.0, 3), round(a + 6.0, 3)
