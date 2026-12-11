"""Mesin perhitungan turunan simbolik: hasil, langkah aturan turunan, dan data grafik."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import sympy as sp

from core.integrator import _format_numeric, generate_plot_data
from core.parser import (
    MAX_DERIVATIVE_ORDER,
    ParseError,
    X_SYMBOL,
    build_derivative_latex,
    to_latex,
)
from core.plotutil import centered_range
from core.steps import _gather_lines, _number_steps

_INVALID_VALUES = (sp.oo, -sp.oo, sp.zoo, sp.nan)


# ----------------------------------------------------------------------
# Utilitas dasar
# ----------------------------------------------------------------------
def _depends(expr: sp.Expr) -> bool:
    return expr.has(X_SYMBOL)


def _prime_latex(order: int, arg: str = "x") -> str:
    """Notasi f'(x), f''(x), f'''(x), atau f^{(n)}(x)."""
    if order <= 3:
        return f"f{chr(39) * order}({arg})"
    return rf"f^{{({order})}}({arg})"


def _prime_plain(order: int, arg: str = "x") -> str:
    """Versi teks biasa dari notasi turunan, misal f'(x) atau f^(4)(x)."""
    return f"f{chr(39) * order}({arg})" if order <= 3 else f"f^({order})({arg})"


def _is_valid_real(value: sp.Expr) -> bool:
    """True bila ``value`` bilangan real hingga (bukan oo, zoo, nan, atau kompleks)."""
    if value in _INVALID_VALUES or value.has(*_INVALID_VALUES):
        return False
    try:
        cval = complex(value.evalf(25))
    except Exception:
        return False
    return abs(cval.imag) < 1e-9 and abs(cval.real) < float("inf")


def _tidy(raw: sp.Expr) -> sp.Expr:
    """Menyederhanakan hasil turunan; ambil bentuk dengan operasi paling sedikit."""
    try:
        simplified = sp.simplify(raw)
    except Exception:
        return raw
    return simplified if sp.count_ops(simplified) <= sp.count_ops(raw) else raw


def _derivative_chain(expr: sp.Expr, order: int) -> List[Tuple[sp.Expr, sp.Expr]]:
    """Daftar pasangan (mentah, sederhana) untuk turunan ke-1 sampai ke-``order``."""
    chain: List[Tuple[sp.Expr, sp.Expr]] = []
    current = expr
    for _ in range(order):
        raw = sp.diff(current, X_SYMBOL)
        simple = _tidy(raw)
        chain.append((raw, simple))
        current = simple
    return chain


def _d_dx(inner_latex: str) -> str:
    return rf"\frac{{d}}{{dx}}\left[{inner_latex}\right]"


# ----------------------------------------------------------------------
# Penjelasan aturan turunan untuk satu suku
# ----------------------------------------------------------------------
def _describe_rule(term: sp.Expr) -> Dict[str, Any]:
    """Mengenali aturan turunan utama pada satu suku dan menyusun penjelasannya."""
    const, core = term.as_independent(X_SYMBOL, as_Add=False)
    d_term = sp.diff(term, X_SYMBOL)
    result_line = rf"{_d_dx(to_latex(term))} = {to_latex(d_term)}"
    const_note = (
        rf"\text{{Faktor konstanta }} {to_latex(const)} \text{{ keluar dari turunan.}}"
        if const != 1 and core != 1
        else ""
    )

    def pack(method: str, description: str, formula: str, *lines: str) -> Dict[str, Any]:
        return {
            "method": method,
            "description": description,
            "latex": _gather_lines(formula, const_note, *lines, result_line),
        }

    if core == 1:
        return pack(
            "Aturan Konstanta",
            "Turunan dari konstanta selalu 0.",
            r"\frac{d}{dx}[c] = 0",
        )

    if core == X_SYMBOL:
        return pack(
            "Aturan Pangkat",
            "Turunan dari x adalah 1.",
            r"\frac{d}{dx}[x] = 1",
        )

    if isinstance(core, sp.Pow):
        base, exponent = core.as_base_exp()
        if not _depends(exponent):
            if base == X_SYMBOL:
                return pack(
                    "Aturan Pangkat",
                    "Turunkan pangkat: kalikan dengan eksponen lalu kurangi eksponen dengan 1.",
                    r"\frac{d}{dx}[x^{n}] = n\,x^{n-1}",
                )
            return pack(
                "Aturan Rantai + Pangkat",
                "Fungsi dalam u = g(x) dipangkatkan konstanta; kalikan dengan turunan u.",
                r"\frac{d}{dx}[u^{n}] = n\,u^{n-1}\cdot u'",
                rf"u = {to_latex(base)}, \quad u' = {to_latex(sp.diff(base, X_SYMBOL))}",
            )
        if not _depends(base):
            return pack(
                "Aturan Eksponensial",
                "Fungsi berbentuk a^u dengan basis konstan: turunannya a^u · ln(a) · u'.",
                r"\frac{d}{dx}[a^{u}] = a^{u}\ln(a)\cdot u'",
                rf"u = {to_latex(exponent)}, \quad u' = {to_latex(sp.diff(exponent, X_SYMBOL))}",
            )
        return pack(
            "Diferensiasi Logaritmik",
            "Basis dan eksponen sama-sama memuat x, sehingga dipakai turunan logaritmik.",
            r"\frac{d}{dx}[u^{v}] = u^{v}\left(v'\ln u + \frac{v\,u'}{u}\right)",
            rf"u = {to_latex(base)}, \quad v = {to_latex(exponent)}",
        )

    if isinstance(core, (sp.exp, sp.sin, sp.cos, sp.tan, sp.log)):
        inner = core.args[0]
        table = {
            sp.exp: ("Aturan Eksponensial", r"\frac{d}{dx}[e^{u}] = e^{u}\cdot u'"),
            sp.sin: ("Aturan Trigonometri", r"\frac{d}{dx}[\sin u] = \cos u \cdot u'"),
            sp.cos: ("Aturan Trigonometri", r"\frac{d}{dx}[\cos u] = -\sin u \cdot u'"),
            sp.tan: ("Aturan Trigonometri", r"\frac{d}{dx}[\tan u] = \sec^{2} u \cdot u'"),
            sp.log: ("Aturan Logaritma Natural", r"\frac{d}{dx}[\ln u] = \frac{u'}{u}"),
        }
        method, formula = table[type(core)]
        if inner == X_SYMBOL:
            return pack(method, "Rumus turunan fungsi dasar dengan u = x (u' = 1).", formula)
        return pack(
            f"{method} + Aturan Rantai",
            "Argumen fungsi bukan x saja, maka dipakai aturan rantai: turunan luar dikali turunan dalam.",
            formula,
            rf"u = {to_latex(inner)}, \quad u' = {to_latex(sp.diff(inner, X_SYMBOL))}",
        )

    if core.is_Mul:
        numer, denom = sp.fraction(core)
        if _depends(denom):
            return pack(
                "Aturan Hasil Bagi",
                "Fungsi berbentuk pecahan u/v dengan v memuat x.",
                r"\frac{d}{dx}\left[\frac{u}{v}\right] = \frac{u'v - uv'}{v^{2}}",
                rf"u = {to_latex(numer)}, \quad v = {to_latex(denom)}",
                rf"u' = {to_latex(sp.diff(numer, X_SYMBOL))}, \quad v' = {to_latex(sp.diff(denom, X_SYMBOL))}",
            )
        factors = [f for f in core.args if _depends(f)]
        u_part = factors[0]
        v_part = sp.Mul(*factors[1:])
        return pack(
            "Aturan Perkalian",
            "Hasil kali dua fungsi u dan v: turunkan salah satu, kalikan yang lain, lalu jumlahkan.",
            r"\frac{d}{dx}[u\,v] = u'v + uv'",
            rf"u = {to_latex(u_part)}, \quad v = {to_latex(v_part)}",
            rf"u' = {to_latex(sp.diff(u_part, X_SYMBOL))}, \quad v' = {to_latex(sp.diff(v_part, X_SYMBOL))}",
        )

    return pack(
        "Aturan Turunan",
        "Turunkan fungsi menggunakan aturan turunan standar.",
        r"\frac{d}{dx}[f(x)]",
    )


def _build_rule_steps(expr: sp.Expr) -> List[Dict[str, Any]]:
    """Langkah penerapan aturan turunan pada f(x) (linearitas jika berupa penjumlahan)."""
    terms = sp.Add.make_args(expr)
    if len(terms) == 1:
        info = _describe_rule(expr)
        return [
            {
                "title": f"Terapkan {info['method']}",
                "method": info["method"],
                "description": info["description"],
                "latex": info["latex"],
            }
        ]

    steps: List[Dict[str, Any]] = [
        {
            "title": "Pecah dengan aturan jumlah (linearitas)",
            "method": "Linearitas",
            "description": "Turunan dari jumlah fungsi sama dengan jumlah turunan tiap suku.",
            "latex": _gather_lines(
                r"\frac{d}{dx}[u + v] = u' + v'",
                rf"{_d_dx(to_latex(expr))} = "
                + " + ".join(_d_dx(to_latex(t)) for t in terms),
            ),
        }
    ]
    for idx, term in enumerate(terms, start=1):
        info = _describe_rule(term)
        steps.append(
            {
                "title": f"Suku {idx}: {info['method']}",
                "method": info["method"],
                "description": info["description"],
                "latex": info["latex"],
            }
        )
    return steps


# ----------------------------------------------------------------------
# Grafik
# ----------------------------------------------------------------------
def generate_derivative_plot(
    expr: sp.Expr,
    order: int = 1,
    point: Optional[sp.Expr] = None,
    x_min: Optional[float] = None,
    x_max: Optional[float] = None,
) -> Dict[str, Any]:
    """Grafik f(x) beserta kurva turunannya (``extra_curves``) dan penanda titik x = a."""
    derivative = _derivative_chain(expr, order)[-1][1]
    default = centered_range(point)
    lo = x_min if x_min is not None else (default[0] if default else None)
    hi = x_max if x_max is not None else (default[1] if default else None)

    plot = generate_plot_data(expr, mode="indefinite", x_min=lo, x_max=hi)
    if default:
        plot["default_x_min"], plot["default_x_max"] = default

    deriv_plot = generate_plot_data(
        derivative, mode="indefinite", x_min=plot["x_min"], x_max=plot["x_max"]
    )
    plot["extra_curves"] = [
        {
            "x": deriv_plot["x"],
            "y": deriv_plot["y"],
            "name": f"{_prime_plain(order)} = {derivative}",
        }
    ]
    plot["y_range"] = [
        min(plot["y_range"][0], deriv_plot["y_range"][0]),
        max(plot["y_range"][1], deriv_plot["y_range"][1]),
    ]

    if point is not None:
        a_f = float(point.evalf())
        if plot["x_min"] <= a_f <= plot["x_max"]:
            plot["bound_markers"] = [{"x": round(a_f, 6), "label": f"x = {point}"}]
    return plot


# ----------------------------------------------------------------------
# Fungsi utama
# ----------------------------------------------------------------------
def compute_derivative(
    expr: sp.Expr,
    order: int = 1,
    point: Optional[sp.Expr] = None,
    x_min: Optional[float] = None,
    x_max: Optional[float] = None,
) -> Dict[str, Any]:
    """Menghitung turunan ke-``order`` dari f(x), opsional dievaluasi di x = ``point``."""
    if not 1 <= order <= MAX_DERIVATIVE_ORDER:
        raise ParseError(f"Orde turunan harus antara 1 sampai {MAX_DERIVATIVE_ORDER}.")
    if point is not None and point in (sp.oo, -sp.oo):
        raise ParseError("Titik x = a harus berupa bilangan real hingga (bukan tak hingga).")
    if point is not None and not _is_valid_real(expr.subs(X_SYMBOL, point)):
        raise ParseError(
            f"f(x) tidak terdefinisi (atau tidak real) di x = {point}, sehingga "
            "turunan di titik itu tidak dapat dihitung."
        )

    chain = _derivative_chain(expr, order)
    result = chain[-1][1]
    problem_latex = build_derivative_latex(expr, order, point)
    prime_x = _prime_latex(order)

    # ---- Langkah penyelesaian ------------------------------------------------
    first_raw, first_simple = chain[0]
    steps: List[Dict[str, Any]] = [
        {
            "title": "Identifikasi soal turunan",
            "method": "Turunan",
            "description": (
                f"Tentukan turunan ke-{order} dari f(x) terhadap x"
                + (" lalu hitung nilainya di titik yang diminta." if point is not None else ".")
            ),
            "latex": _gather_lines(rf"f(x) = {to_latex(expr)}", problem_latex),
        }
    ]
    steps.extend(_build_rule_steps(expr))

    if first_raw != first_simple:
        steps.append(
            {
                "title": "Sederhanakan hasil",
                "method": "Aljabar",
                "description": "Rapikan bentuk hasil turunan secara aljabar.",
                "latex": rf"{_prime_latex(1)} = {to_latex(first_raw)} = {to_latex(first_simple)}",
            }
        )
    elif order > 1:
        steps.append(
            {
                "title": "Turunan pertama",
                "method": "Turunan",
                "description": "Hasil turunan pertama yang akan diturunkan kembali.",
                "latex": rf"{_prime_latex(1)} = {to_latex(first_simple)}",
            }
        )

    for k in range(2, order + 1):
        prev_simple = chain[k - 2][1]
        raw_k, simple_k = chain[k - 1]
        shown = to_latex(simple_k) if raw_k == simple_k else f"{to_latex(raw_k)} = {to_latex(simple_k)}"
        steps.append(
            {
                "title": f"Turunan ke-{k}",
                "method": "Turunan berulang",
                "description": f"Turunkan kembali hasil turunan ke-{k - 1}.",
                "latex": rf"{_prime_latex(k)} = {_d_dx(to_latex(prev_simple))} = {shown}",
            }
        )

    # ---- Evaluasi di titik -----------------------------------------------------
    status = "success"
    status_label = "Berhasil"
    note = ""
    numeric_str: Optional[str] = None
    value_expr: Optional[sp.Expr] = None
    general_line = rf"{prime_x} = {to_latex(result)}"

    if point is not None:
        point_latex = to_latex(point)
        value = result.subs(X_SYMBOL, point)
        try:
            value = sp.simplify(value)
        except Exception:
            pass

        if _is_valid_real(value):
            value_expr = value
            numeric_str = _format_numeric(float(complex(value.evalf(25)).real))
            steps.append(
                {
                    "title": f"Substitusi x = {point}",
                    "method": "Evaluasi titik",
                    "description": f"Ganti x dengan {point} pada hasil turunan.",
                    "latex": rf"{_prime_latex(order, point_latex)} = {to_latex(value)} \approx {numeric_str}",
                }
            )
            result_latex = _gather_lines(general_line, rf"{_prime_latex(order, point_latex)} = {to_latex(value)}")
            plain_result = f"{_prime_plain(order)} = {result}; {_prime_plain(order, str(point))} = {value}"
        else:
            status = "divergent"
            status_label = "Tidak terdefinisi"
            note = (
                f"Turunan ke-{order} tidak terdefinisi di x = {point} "
                "(misalnya garis singgung vertikal atau pembagian dengan nol)."
            )
            steps.append(
                {
                    "title": f"Substitusi x = {point}",
                    "method": "Evaluasi titik",
                    "description": f"Mengganti x dengan {point} menghasilkan nilai tak terdefinisi.",
                    "latex": rf"{_prime_latex(order, point_latex)} \;\text{{tidak terdefinisi}}",
                    "note": note,
                }
            )
            result_latex = _gather_lines(general_line, r"\text{Tidak terdefinisi di titik tersebut}")
            plain_result = f"{_prime_plain(order)} = {result}; tidak terdefinisi di x = {point}"
    else:
        result_latex = general_line
        plain_result = f"{_prime_plain(order)} = {result}"

    steps.append(
        {
            "title": "Hasil akhir",
            "method": "Kesimpulan",
            "description": f"Turunan ke-{order} dari f(x) terhadap x.",
            "latex": general_line,
        }
    )

    plot = generate_derivative_plot(expr, order, point, x_min, x_max)

    return {
        "mode": "derivative",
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
