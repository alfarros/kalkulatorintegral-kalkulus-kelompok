"""Mesin perhitungan limit: nilai, limit kiri/kanan, tak hingga, langkah, dan grafik."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import sympy as sp

from core.integrator import _format_numeric, generate_plot_data
from core.parser import (
    ParseError,
    VALID_DIRECTIONS,
    X_SYMBOL,
    build_limit_latex,
    to_latex,
)
from core.plotutil import centered_range
from core.steps import _gather_lines, _number_steps

_INFINITIES = (sp.oo, -sp.oo)


# ----------------------------------------------------------------------
# Utilitas
# ----------------------------------------------------------------------
def _is_finite_real(value: Optional[sp.Expr]) -> bool:
    """True bila ``value`` bilangan real hingga."""
    if value is None or isinstance(value, sp.AccumBounds):
        return False
    if value in (sp.oo, -sp.oo, sp.zoo, sp.nan) or value.has(sp.oo, -sp.oo, sp.zoo, sp.nan, sp.I):
        return False
    try:
        cval = complex(value.evalf(25))
    except Exception:
        return False
    return abs(cval.imag) < 1e-9


def _plain(value: Optional[sp.Expr]) -> str:
    """Teks bacaan nilai limit (∞, -∞, tidak terdefinisi, atau bilangan)."""
    if value is None:
        return "tidak terdefinisi"
    if value == sp.oo:
        return "∞"
    if value == -sp.oo:
        return "-∞"
    return str(value).replace("pi", "π").replace("oo", "∞")


def _latex_value(value: Optional[sp.Expr]) -> str:
    return r"\text{tidak terdefinisi}" if value is None else to_latex(value)


def _safe_limit(expr: sp.Expr, point: sp.Expr, side: str = "+") -> Optional[sp.Expr]:
    """sp.limit yang aman: None bila gagal; ``side`` diabaikan untuk titik tak hingga."""
    try:
        if point in _INFINITIES:
            return sp.limit(expr, X_SYMBOL, point)
        return sp.limit(expr, X_SYMBOL, point, side)
    except Exception:
        return None


def _defined_near(expr: sp.Expr, point: sp.Expr, side: str) -> bool:
    """Memeriksa numerik apakah f(x) bernilai real di dekat titik pada sisi ``side``."""
    sign = -1.0 if side == "-" else 1.0
    if point == sp.oo:
        probe = 1e3
    elif point == -sp.oo:
        probe = -1e3
    else:
        probe = float(point.evalf()) + sign * 1e-3
    try:
        fn = sp.lambdify(X_SYMBOL, expr, modules=["cmath"])
        value = complex(fn(probe))
    except Exception:
        return True  # tidak bisa memutuskan (mis. overflow): jangan blokir
    return abs(value.imag) <= 1e-9


def _same(a: Optional[sp.Expr], b: Optional[sp.Expr]) -> bool:
    if a is None or b is None:
        return False
    if a == b:
        return True
    try:
        return sp.simplify(a - b) == 0
    except Exception:
        return False


def _value_at(expr: sp.Expr, point: sp.Expr) -> Optional[sp.Expr]:
    """Nilai ekspresi di titik (substitusi, lalu limit bila hasilnya tak tentu)."""
    if not expr.has(X_SYMBOL):
        return expr
    if point not in _INFINITIES:
        sub = expr.subs(X_SYMBOL, point)
        if sub not in (sp.nan, sp.zoo) and not sub.has(sp.nan, sp.zoo):
            return sub
    return _safe_limit(expr, point)


def _indeterminate_form(expr: sp.Expr, point: sp.Expr) -> Tuple[str, str, Optional[sp.Expr], Optional[sp.Expr]]:
    """Mengenali bentuk hasil substitusi: (kode, latex, pembilang, penyebut)."""
    numer, denom = sp.fraction(sp.together(expr))
    if denom.has(X_SYMBOL):
        n0, d0 = _value_at(numer, point), _value_at(denom, point)
        if n0 == 0 and d0 == 0:
            return "0/0", r"\frac{0}{0}", numer, denom
        if n0 in _INFINITIES and d0 in _INFINITIES:
            return "inf/inf", r"\frac{\infty}{\infty}", numer, denom
        if d0 == 0 and n0 is not None and n0 != 0:
            return "k/0", r"\frac{k}{0}", numer, denom
    sub = expr.subs(X_SYMBOL, point) if point not in _INFINITIES else None
    if sub in (sp.zoo, sp.oo, -sp.oo):
        return "k/0", r"\frac{k}{0}", None, None
    return "other", r"\text{bentuk tak tentu}", None, None


# ----------------------------------------------------------------------
# Penentuan nilai limit
# ----------------------------------------------------------------------
def _resolve_limit(
    expr: sp.Expr,
    point: sp.Expr,
    direction: str,
) -> Dict[str, Any]:
    """Menghitung limit dan menjelaskan kasusnya.

    Mengembalikan dict: ``value`` (None bila tidak ada), ``kind`` (finite | infinite |
    dne), ``left``, ``right`` (None bila tak dihitung/tak terdefinisi), ``reason``.
    """
    info: Dict[str, Any] = {"value": None, "kind": "dne", "left": None, "right": None, "reason": ""}

    if point in _INFINITIES:
        if not _defined_near(expr, point, "+"):
            info["reason"] = "Fungsi tidak bernilai real untuk x yang sangat besar pada arah ini."
            return info
        value = _safe_limit(expr, point)
    elif direction in ("left", "right"):
        side = "-" if direction == "left" else "+"
        if not _defined_near(expr, point, side):
            info["reason"] = (
                f"Fungsi tidak bernilai real di sisi {'kiri' if side == '-' else 'kanan'} x = {point}."
            )
            return info
        value = _safe_limit(expr, point, side)
        info["left" if side == "-" else "right"] = value
    else:
        left_ok = _defined_near(expr, point, "-")
        right_ok = _defined_near(expr, point, "+")
        left = _safe_limit(expr, point, "-") if left_ok else None
        right = _safe_limit(expr, point, "+") if right_ok else None
        info["left"], info["right"] = left, right
        if not (left_ok and right_ok):
            side_txt = "kiri" if not left_ok else "kanan"
            info["reason"] = (
                f"Fungsi tidak terdefinisi (tidak real) di sisi {side_txt} x = {point}, sehingga "
                "limit dua sisi tidak ada. Coba limit satu sisi pada sisi yang terdefinisi."
            )
            return info
        if not _same(left, right):
            info["reason"] = (
                f"Limit kiri ({_plain(left)}) tidak sama dengan limit kanan ({_plain(right)}), "
                "sehingga limit dua sisi tidak ada."
            )
            return info
        value = left

    if value is None or isinstance(value, sp.AccumBounds):
        info["reason"] = "Fungsi berosilasi sehingga tidak mendekati satu nilai tertentu."
        return info
    if value in (sp.zoo, sp.nan) or value.has(sp.I) or isinstance(value, sp.Limit):
        info["reason"] = "Nilai limit tidak terdefinisi sebagai bilangan real."
        return info

    info["value"] = value
    info["kind"] = "infinite" if value in _INFINITIES else "finite"
    return info


# ----------------------------------------------------------------------
# Langkah penyelesaian
# ----------------------------------------------------------------------
def _degree_step(expr: sp.Expr, point: sp.Expr, value: Optional[sp.Expr]) -> Optional[Dict[str, Any]]:
    """Langkah perbandingan derajat untuk fungsi rasional saat x → ±∞."""
    numer, denom = sp.fraction(sp.together(expr))
    if not (denom.has(X_SYMBOL) and numer.is_polynomial(X_SYMBOL) and denom.is_polynomial(X_SYMBOL)):
        return None
    p, q = sp.Poly(numer, X_SYMBOL), sp.Poly(denom, X_SYMBOL)
    n, m = p.degree(), q.degree()
    if n < m:
        verdict = "Derajat pembilang lebih kecil dari penyebut, sehingga limitnya 0."
    elif n == m:
        verdict = "Derajat sama, sehingga limit = perbandingan koefisien pangkat tertinggi."
    else:
        verdict = "Derajat pembilang lebih besar dari penyebut, sehingga limit menuju tak hingga."
    return {
        "title": "Bandingkan derajat pembilang dan penyebut",
        "method": "Pangkat tertinggi",
        "description": f"Bagi pembilang dan penyebut dengan x^{m}. {verdict}",
        "latex": _gather_lines(
            rf"\deg(\text{{pembilang}}) = {n}, \quad \deg(\text{{penyebut}}) = {m}",
            rf"\text{{koefisien utama: }} {to_latex(p.LC())} \text{{ dan }} {to_latex(q.LC())}",
        ),
    }


def _lhopital_steps(numer: sp.Expr, denom: sp.Expr, point: sp.Expr) -> List[Dict[str, Any]]:
    """Penerapan aturan L'Hôpital berulang (maksimal 3 kali) sampai bentuk tak tentu hilang."""
    steps: List[Dict[str, Any]] = []
    n_cur, d_cur = numer, denom
    for i in range(1, 4):
        n_next, d_next = sp.diff(n_cur, X_SYMBOL), sp.diff(d_cur, X_SYMBOL)
        if d_next == 0:
            break
        ratio = sp.simplify(n_next / d_next)
        n0, d0 = _value_at(n_next, point), _value_at(d_next, point)
        still_indeterminate = (n0 == 0 and d0 == 0) or (n0 in _INFINITIES and d0 in _INFINITIES)
        steps.append(
            {
                "title": f"Aturan L'Hôpital (ke-{i})",
                "method": "L'Hôpital",
                "description": (
                    "Karena berbentuk 0/0 atau ∞/∞, turunkan pembilang dan penyebut secara terpisah."
                    if i == 1
                    else "Masih berbentuk tak tentu, terapkan L'Hôpital sekali lagi."
                ),
                "latex": rf"\lim \frac{{f(x)}}{{g(x)}} = \lim \frac{{f'(x)}}{{g'(x)}} = \lim {to_latex(ratio)}",
            }
        )
        if not still_indeterminate:
            break
        n_cur, d_cur = n_next, d_next
    return steps


def _build_steps(
    expr: sp.Expr,
    point: sp.Expr,
    direction: str,
    info: Dict[str, Any],
    problem_latex: str,
) -> List[Dict[str, Any]]:
    value = info["value"]
    is_inf_point = point in _INFINITIES
    steps: List[Dict[str, Any]] = [
        {
            "title": "Identifikasi soal limit",
            "method": "Limit",
            "description": (
                "Tentukan nilai yang didekati f(x) saat x mendekati "
                + ("tak hingga." if is_inf_point else f"{point}.")
            ),
            "latex": _gather_lines(rf"f(x) = {to_latex(expr)}", problem_latex),
        }
    ]

    resolved_by_substitution = False

    if not is_inf_point:
        sub = expr.subs(X_SYMBOL, point)
        if _is_finite_real(sub):
            resolved_by_substitution = True
            steps.append(
                {
                    "title": "Substitusi langsung",
                    "method": "Kontinuitas",
                    "description": f"Substitusi x = {point} menghasilkan bilangan hingga, sehingga limit = f({point}).",
                    "latex": rf"f({to_latex(point)}) = {to_latex(sub)}",
                }
            )

    if not resolved_by_substitution:
        code, form_latex, numer, denom = _indeterminate_form(expr, point)
        if not is_inf_point:
            steps.append(
                {
                    "title": "Substitusi langsung",
                    "method": "Substitusi",
                    "description": f"Substitusi x = {point} tidak langsung memberi nilai hingga.",
                    "latex": rf"f({to_latex(point)}) \to {form_latex}",
                }
            )

        technique_added = False
        if is_inf_point:
            degree = _degree_step(expr, point, value)
            if degree:
                steps.append(degree)
                technique_added = True

        if not technique_added and code in ("0/0", "inf/inf") and numer is not None:
            if code == "0/0" and not is_inf_point:
                cancelled = sp.cancel(sp.together(expr))
                if cancelled != expr and _is_finite_real(cancelled.subs(X_SYMBOL, point)):
                    steps.append(
                        {
                            "title": "Faktorkan dan sederhanakan",
                            "method": "Faktorisasi",
                            "description": "Faktor yang membuat nol dicoret, lalu substitusi ulang.",
                            "latex": _gather_lines(
                                rf"f(x) = {to_latex(sp.factor(expr))} = {to_latex(cancelled)}",
                                rf"f({to_latex(point)}) = {to_latex(cancelled.subs(X_SYMBOL, point))}",
                            ),
                        }
                    )
                    technique_added = True
            if not technique_added:
                lh = _lhopital_steps(numer, denom, point)
                if lh:
                    steps.extend(lh)
                    technique_added = True

        if not technique_added and info["kind"] == "finite":
            steps.append(
                {
                    "title": "Evaluasi limit",
                    "method": "Analisis simbolik",
                    "description": "Limit dievaluasi dengan penyederhanaan/ekspansi deret oleh SymPy.",
                    "latex": rf"{problem_latex} = {to_latex(value)}",
                }
            )

        if not is_inf_point and direction == "both":
            steps.append(
                {
                    "title": "Periksa limit kiri dan kanan",
                    "method": "Limit satu sisi",
                    "description": (
                        "Limit dua sisi ada jika limit kiri sama dengan limit kanan."
                    ),
                    "latex": _gather_lines(
                        rf"\lim_{{x \to {to_latex(point)}^{{-}}}} f(x) = {_latex_value(info['left'])}",
                        rf"\lim_{{x \to {to_latex(point)}^{{+}}}} f(x) = {_latex_value(info['right'])}",
                    ),
                    "note": info["reason"] if info["kind"] == "dne" else "",
                }
            )

    if info["kind"] == "dne":
        final_latex = rf"{problem_latex} \;\text{{tidak ada}}"
        final_note = info["reason"]
    else:
        final_latex = rf"{problem_latex} = {to_latex(value)}"
        final_note = ""
    steps.append(
        {
            "title": "Hasil akhir",
            "method": "Kesimpulan",
            "description": "Nilai limit fungsi.",
            "latex": final_latex,
            "note": final_note,
        }
    )
    return steps


# ----------------------------------------------------------------------
# Grafik
# ----------------------------------------------------------------------
def generate_limit_plot(
    expr: sp.Expr,
    point: sp.Expr,
    x_min: Optional[float] = None,
    x_max: Optional[float] = None,
) -> Dict[str, Any]:
    """Grafik f(x) berpusat di titik limit, dengan penanda garis x = a."""
    default = centered_range(point)
    lo = x_min if x_min is not None else (default[0] if default else None)
    hi = x_max if x_max is not None else (default[1] if default else None)
    plot = generate_plot_data(expr, mode="indefinite", x_min=lo, x_max=hi)
    if default:
        plot["default_x_min"], plot["default_x_max"] = default
    if point not in _INFINITIES:
        a_f = float(point.evalf())
        if plot["x_min"] <= a_f <= plot["x_max"]:
            plot["bound_markers"] = [{"x": round(a_f, 6), "label": f"x → {point}"}]
    return plot


# ----------------------------------------------------------------------
# Fungsi utama
# ----------------------------------------------------------------------
def compute_limit(
    expr: sp.Expr,
    point: Optional[sp.Expr],
    direction: str = "both",
    x_min: Optional[float] = None,
    x_max: Optional[float] = None,
) -> Dict[str, Any]:
    """Menghitung lim_{x→point} f(x) lengkap dengan status, langkah, dan grafik."""
    if point is None:
        raise ParseError("Titik x → a wajib diisi untuk menghitung limit.")
    if direction not in VALID_DIRECTIONS:
        raise ParseError("Arah limit harus 'both', 'left', atau 'right'.")

    info = _resolve_limit(expr, point, direction)
    problem_latex = build_limit_latex(expr, point, direction)
    value = info["value"]
    numeric_str: Optional[str] = None
    note = ""

    if info["kind"] == "finite":
        status, status_label = "success", "Berhasil"
        result_latex = to_latex(value)
        plain_result = _plain(value)
        if not value.is_Rational:
            numeric_str = _format_numeric(float(complex(value.evalf(25)).real))
            plain_result = f"{plain_result} (≈ {numeric_str})"
    elif info["kind"] == "infinite":
        status = "no_closed_form"
        status_label = "Menuju ∞" if value == sp.oo else "Menuju -∞"
        result_latex = to_latex(value)
        plain_result = _plain(value)
        note = (
            "Nilai fungsi tumbuh tanpa batas, sehingga limit tidak berupa bilangan hingga "
            f"(ditulis = {_plain(value)})."
        )
    else:
        status, status_label = "divergent", "Limit tidak ada"
        result_latex = r"\text{Limit tidak ada}"
        plain_result = "Limit tidak ada"
        note = info["reason"]

    steps = _build_steps(expr, point, direction, info, problem_latex)
    plot = generate_limit_plot(expr, point, x_min, x_max)

    return {
        "mode": "limit",
        "status": status,
        "status_label": status_label,
        "problem_latex": problem_latex,
        "result_latex": result_latex,
        "plain_result": plain_result,
        "numeric_approx": numeric_str,
        "note": note,
        "steps": _number_steps(steps),
        "plot": plot,
    }
