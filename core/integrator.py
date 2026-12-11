"""Mesin perhitungan integral simbolik, numerik, deteksi divergensi, dan data grafik."""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import mpmath
import sympy as sp
from sympy.calculus.util import singularities as sympy_singularities

from core.parser import ParseError, X_SYMBOL, build_integral_latex, to_latex
from core.steps import build_steps, format_antiderivative_latex

# Fungsi khusus / non-elementer yang menandakan tidak ada bentuk tertutup elementer
NON_ELEMENTARY_TYPES = (
    sp.Integral,
    sp.erf,
    sp.erfc,
    sp.erfi,
    sp.erf2,
    sp.Si,
    sp.Ci,
    sp.Shi,
    sp.Chi,
    sp.Ei,
    sp.li,
    sp.expint,
    sp.fresnels,
    sp.fresnelc,
    sp.polylog,
    sp.lerchphi,
    sp.hyper,
    sp.meijerg,
    sp.gamma,
    sp.lowergamma,
    sp.uppergamma,
    sp.besselj,
    sp.bessely,
    sp.besseli,
    sp.besselk,
    sp.LambertW,
    sp.elliptic_k,
    sp.elliptic_f,
    sp.elliptic_e,
    sp.elliptic_pi,
)


def _has_non_elementary(expr: sp.Expr) -> bool:
    """Memeriksa apakah ekspresi mengandung fungsi non-elementer atau integral tak terevaluasi."""
    if expr is None:
        return True
    return any(isinstance(node, NON_ELEMENTARY_TYPES) for node in sp.preorder_traversal(expr))


def _is_divergent_value(val: sp.Expr) -> bool:
    """Memeriksa apakah nilai hasil SymPy menandakan integral divergen."""
    if val in (sp.oo, -sp.oo, sp.zoo, sp.nan):
        return True
    if isinstance(val, sp.AccumBounds):
        return True
    if val.has(sp.oo, -sp.oo, sp.zoo, sp.nan, sp.AccumBounds):
        return True
    return False


def _format_numeric(val: float) -> str:
    """Memformat angka float ke 6 desimal tanpa '-0.000000'."""
    if abs(val) < 1e-12:
        val = 0.0
    return f"{val:.6f}"


def _find_interval_singularities(
    expr: sp.Expr,
    lo: sp.Expr,
    hi: sp.Expr,
) -> Tuple[List[sp.Expr], bool]:
    """Mencari titik singularitas real f(x) pada interval [lo, hi].

    Mengembalikan tuple (daftar_titik_hingga, apakah_tak_hingga_banyak).
    """
    try:
        domain = sp.Interval(lo, hi)
        sing_set = sympy_singularities(expr, X_SYMBOL, domain=domain)
    except Exception:
        return [], False

    if sing_set is sp.EmptySet:
        return [], False

    if isinstance(sing_set, sp.FiniteSet):
        pts = [p for p in sing_set if p.is_real is not False and p not in (sp.oo, -sp.oo)]
        try:
            pts.sort(key=lambda p: float(p.evalf()))
        except Exception:
            pass
        return pts, False

    # Jika himpunan singularitas tak hingga (misal tan(x) pada (-oo, oo))
    return [], True


def _check_interior_pole_divergence(
    expr: sp.Expr,
    lo: sp.Expr,
    hi: sp.Expr,
    sing_points: List[sp.Expr],
) -> Optional[sp.Expr]:
    """Memeriksa apakah singularitas di dalam (lo, hi) menyebabkan integral divergen.

    Mengembalikan titik singularitas penyebab divergensi, atau None jika aman.
    """
    for c in sing_points:
        is_interior = False
        try:
            if (lo == -sp.oo or lo < c) and (hi == sp.oo or c < hi):
                is_interior = True
        except TypeError:
            continue

        if not is_interior:
            continue

        # Uji integral tak wajar di sisi kiri dan kanan titik c
        try:
            # Ambil jendela kecil di sekitar c jika lo/hi tak hingga
            left_bound = lo if lo != -sp.oo else c - 1
            right_bound = hi if hi != sp.oo else c + 1
            left_int = sp.integrate(expr, (X_SYMBOL, left_bound, c))
            right_int = sp.integrate(expr, (X_SYMBOL, c, right_bound))
            if _is_divergent_value(left_int) or _is_divergent_value(right_int):
                return c
        except Exception:
            return c

    return None


def _evaluate_numeric(
    expr: sp.Expr,
    lower: sp.Expr,
    upper: sp.Expr,
    exact_expr: Optional[sp.Expr] = None,
) -> Optional[float]:
    """Menghitung aproksimasi numerik integral tentu (evalf lalu fallback mpmath.quad)."""
    # 1. Jika sudah ada bentuk simbolik / fungsi khusus tanpa Integral mentah
    if exact_expr is not None and not exact_expr.has(sp.Integral):
        try:
            cval = complex(exact_expr.evalf(25))
            if abs(cval.imag) < 1e-9 and math.isfinite(cval.real):
                return float(cval.real)
        except Exception:
            pass

    # 2. Fallback kuadratur numerik presisi tinggi dengan mpmath.quad
    try:
        fn = sp.lambdify(X_SYMBOL, expr, modules=["mpmath"])
        a_mp = -mpmath.inf if lower == -sp.oo else (mpmath.inf if lower == sp.oo else mpmath.mpf(str(lower.evalf(25))))
        b_mp = -mpmath.inf if upper == -sp.oo else (mpmath.inf if upper == sp.oo else mpmath.mpf(str(upper.evalf(25))))

        with mpmath.workdps(25):
            val = mpmath.quad(fn, [a_mp, b_mp])
            cval = complex(val)
            if abs(cval.imag) < 1e-8 and math.isfinite(cval.real):
                return float(cval.real)
    except Exception:
        return None

    return None


def _check_real_domain_violation(
    expr: sp.Expr,
    lo: sp.Expr,
    hi: sp.Expr,
) -> Optional[str]:
    """Mendeteksi jika fungsi menghasilkan nilai kompleks pada sebagian interval real [lo, hi]."""
    if lo == -sp.oo or hi == sp.oo:
        return None

    try:
        a_f = float(lo.evalf())
        b_f = float(hi.evalf())
        fn = sp.lambdify(X_SYMBOL, expr, modules=["cmath"])
    except Exception:
        return None

    # Uji beberapa titik sampel di dalam (a, b)
    for i in range(1, 10):
        t = a_f + (b_f - a_f) * (i / 10.0)
        try:
            val = complex(fn(t))
            if abs(val.imag) > 1e-7:
                lo_txt = str(lo).replace("pi", "π")
                hi_txt = str(hi).replace("pi", "π")
                return (
                    f"Fungsi tidak bernilai real pada sebagian interval [{lo_txt}, {hi_txt}] "
                    "(misalnya ln(x) atau sqrt(x) pada x < 0)."
                )
        except Exception:
            continue
    return None


def _safe_eval_point(fn, x_val: float) -> Optional[float]:
    """Mengevaluasi f(x) pada satu titik real dengan aman (mengembalikan None jika tak terdefinisi)."""
    try:
        y = fn(x_val)
        if isinstance(y, complex):
            if abs(y.imag) > 1e-7:
                return None
            y = y.real
        y_float = float(y)
        if not math.isfinite(y_float):
            return None
        return y_float
    except Exception:
        return None


def _default_plot_range(
    expr: sp.Expr,
    mode: str,
    lower: Optional[sp.Expr],
    upper: Optional[sp.Expr],
) -> Tuple[float, float]:
    """Menentukan rentang sumbu-x awal yang proporsional untuk grafik Plotly."""
    if mode == "definite" and lower is not None and upper is not None:
        a_inf = lower in (sp.oo, -sp.oo)
        b_inf = upper in (sp.oo, -sp.oo)

        if a_inf and b_inf:
            return -6.0, 6.0
        if not a_inf and b_inf:
            a_f = float(lower.evalf())
            return (a_f - 1.5, a_f + 10.0) if upper == sp.oo else (a_f - 10.0, a_f + 1.5)
        if a_inf and not b_inf:
            b_f = float(upper.evalf())
            return (b_f - 10.0, b_f + 1.5) if lower == -sp.oo else (b_f - 1.5, b_f + 10.0)

        a_f = float(lower.evalf())
        b_f = float(upper.evalf())
        lo_f, hi_f = min(a_f, b_f), max(a_f, b_f)
        span = hi_f - lo_f
        pad = max(1.5, span * 0.35) if span > 0 else 3.0
        return round(lo_f - pad, 3), round(hi_f + pad, 3)

    # Mode tak tentu: jika fungsi butuh x > 0 (ln(x) atau sqrt(x)), geser jendela ke kanan
    if expr.has(sp.log) or any(
        isinstance(n, sp.Pow) and n.exp.is_Rational and not n.exp.is_Integer and n.base == X_SYMBOL
        for n in sp.preorder_traversal(expr)
    ):
        return -1.0, 6.0

    return -5.0, 5.0


def generate_plot_data(
    expr: sp.Expr,
    mode: str = "indefinite",
    lower: Optional[sp.Expr] = None,
    upper: Optional[sp.Expr] = None,
    x_min: Optional[float] = None,
    x_max: Optional[float] = None,
    status: str = "success",
    singularities: Optional[List[sp.Expr]] = None,
) -> Dict[str, Any]:
    """Menghasilkan titik kurva, segmen arsir integral tentu, dan rentang sumbu rapi."""
    default_min, default_max = _default_plot_range(expr, mode, lower, upper)
    x_lo = default_min if x_min is None else float(x_min)
    x_hi = default_max if x_max is None else float(x_max)

    if not math.isfinite(x_lo) or not math.isfinite(x_hi) or x_lo >= x_hi:
        raise ParseError("Rentang grafik tidak valid: x min harus lebih kecil dari x max.")

    if x_hi - x_lo > 10000:
        raise ParseError("Rentang sumbu-x terlalu lebar (maksimal 10.000 satuan).")

    # Kompilasi fungsi numerik cepat memakai math standar Python
    try:
        fn = sp.lambdify(X_SYMBOL, expr, modules=["math"])
    except Exception:
        fn = sp.lambdify(X_SYMBOL, expr, modules=["mpmath"])

    num_samples = 500
    step = (x_hi - x_lo) / (num_samples - 1)
    xs_raw = [x_lo + i * step for i in range(num_samples)]
    ys_raw = [_safe_eval_point(fn, xv) for xv in xs_raw]

    # Hitung batas y yang sehat agar asimtot vertikal tidak mengecilkan kurva
    finite_ys = sorted(abs(y) for y in ys_raw if y is not None)
    if finite_ys:
        p92 = finite_ys[min(len(finite_ys) - 1, int(len(finite_ys) * 0.92))]
        y_cap = max(12.0, min(1000.0, p92 * 6.0 + 4.0))
    else:
        y_cap = 20.0

    # Sisipkan None pada titik ekstrem & lonjakan diskontinuitas (asimtot)
    xs_curve: List[Optional[float]] = []
    ys_curve: List[Optional[float]] = []
    prev_y: Optional[float] = None

    for xv, yv in zip(xs_raw, ys_raw):
        if yv is None or abs(yv) > y_cap:
            if ys_curve and ys_curve[-1] is not None:
                xs_curve.append(None)
                ys_curve.append(None)
            prev_y = None
            continue

        # Deteksi lompatan tajam (misal 1/x melintasi 0 atau tan(x) melintasi pi/2)
        if prev_y is not None and abs(yv - prev_y) > y_cap * 0.65 and (yv * prev_y < 0):
            xs_curve.append(None)
            ys_curve.append(None)

        xs_curve.append(round(xv, 6))
        ys_curve.append(round(yv, 6))
        prev_y = yv

    # Hitung y_range ideal untuk tampilan awal Plotly
    plotted_ys = [y for y in ys_curve if y is not None]
    if plotted_ys:
        y_min_val = min(plotted_ys)
        y_max_val = max(plotted_ys)
        y_span = y_max_val - y_min_val
        y_pad = max(0.8, y_span * 0.18) if y_span > 1e-6 else 2.0
        y_range = [round(min(0.0, y_min_val) - y_pad, 4), round(max(0.0, y_max_val) + y_pad, 4)]
    else:
        y_range = [-5.0, 5.0]

    # Segmen area terarsir untuk mode integral tentu
    shaded_segments: List[Dict[str, List[float]]] = []
    bound_markers: List[Dict[str, Any]] = []

    if mode == "definite" and lower is not None and upper is not None:
        a_f = -math.inf if lower == -sp.oo else (math.inf if lower == sp.oo else float(lower.evalf()))
        b_f = -math.inf if upper == -sp.oo else (math.inf if upper == sp.oo else float(upper.evalf()))

        if math.isfinite(a_f) and x_lo <= a_f <= x_hi:
            bound_markers.append({"x": round(a_f, 6), "label": f"a = {lower}"})
        if math.isfinite(b_f) and x_lo <= b_f <= x_hi and b_f != a_f:
            bound_markers.append({"x": round(b_f, 6), "label": f"b = {upper}"})

        shade_lo = max(x_lo, min(a_f, b_f))
        shade_hi = min(x_hi, max(a_f, b_f))

        if shade_lo < shade_hi:
            shade_samples = 300
            s_step = (shade_hi - shade_lo) / (shade_samples - 1)
            seg_x: List[float] = []
            seg_y: List[float] = []
            prev_sy: Optional[float] = None

            for i in range(shade_samples):
                sx = shade_lo + i * s_step
                sy = _safe_eval_point(fn, sx)
                is_jump = (
                    sy is not None
                    and prev_sy is not None
                    and abs(sy - prev_sy) > y_cap * 0.65
                    and (sy * prev_sy < 0)
                )
                if sy is None or abs(sy) > y_cap or is_jump:
                    if len(seg_x) >= 2:
                        shaded_segments.append({"x": seg_x, "y": seg_y})
                    seg_x, seg_y = [], []
                    prev_sy = None
                    if sy is not None and abs(sy) <= y_cap and is_jump:
                        seg_x.append(round(sx, 6))
                        seg_y.append(round(sy, 6))
                        prev_sy = sy
                    continue

                seg_x.append(round(sx, 6))
                seg_y.append(round(sy, 6))
                prev_sy = sy

            if len(seg_x) >= 2:
                shaded_segments.append({"x": seg_x, "y": seg_y})

    # Kumpulkan posisi asimtot vertikal dalam rentang grafik [x_lo, x_hi]
    asymptotes: List[float] = []
    plot_sings, _ = _find_interval_singularities(expr, sp.Float(x_lo), sp.Float(x_hi))
    combined_sings = list(plot_sings)
    if singularities:
        combined_sings.extend(singularities)
    seen_asym = set()
    for pt in combined_sings:
        try:
            pf = round(float(pt.evalf()), 6)
            if x_lo < pf < x_hi and pf not in seen_asym:
                seen_asym.add(pf)
                asymptotes.append(pf)
        except Exception:
            continue

    return {
        "x": xs_curve,
        "y": ys_curve,
        "x_min": round(x_lo, 4),
        "x_max": round(x_hi, 4),
        "default_x_min": round(default_min, 4),
        "default_x_max": round(default_max, 4),
        "y_range": y_range,
        "shaded_segments": shaded_segments,
        "bound_markers": bound_markers,
        "asymptotes": asymptotes,
        "is_divergent": status == "divergent",
        "expression_label": f"f(x) = {expr}",
    }


def compute_integral(
    expr: sp.Expr,
    mode: str = "indefinite",
    lower: Optional[sp.Expr] = None,
    upper: Optional[sp.Expr] = None,
    x_min: Optional[float] = None,
    x_max: Optional[float] = None,
) -> Dict[str, Any]:
    """Menghitung integral tak tentu atau tentu lengkap dengan status, langkah, dan grafik."""
    if mode not in ("indefinite", "definite"):
        raise ParseError("Mode integral tidak valid. Pilih 'indefinite' atau 'definite'.")

    problem_latex = build_integral_latex(expr, mode=mode, lower=lower, upper=upper)

    # ==================================================================
    # MODE 1: INTEGRAL TAK TENTU
    # ==================================================================
    if mode == "indefinite":
        try:
            antideriv = sp.integrate(expr, X_SYMBOL)
        except Exception as exc:
            raise ParseError(f"Gagal menghitung integral tak tentu: {exc}") from exc

        if _has_non_elementary(antideriv):
            status = "no_closed_form"
            status_label = "Tidak ada bentuk tertutup"
            has_special = not isinstance(antideriv, sp.Integral) and not antideriv.has(sp.Integral)
            special_latex = rf"{to_latex(antideriv)} + C" if has_special else None
            result_latex = (
                special_latex
                if special_latex
                else r"\text{Tidak ada bentuk tertutup elementer}"
            )
            plain_result = (
                f"{antideriv} + C (fungsi khusus non-elementer)"
                if has_special
                else "Tidak ada bentuk tertutup elementer"
            )
            note = (
                "Fungsi ini tidak memiliki antiturunan dalam bentuk fungsi elementer. "
                "Beralihlah ke mode Integral Tentu untuk mendapatkan aproksimasi numerik."
            )
            steps = build_steps(
                expr=expr,
                mode="indefinite",
                status=status,
                special_latex=special_latex,
            )
        else:
            status = "success"
            status_label = "Berhasil"
            anti_latex = format_antiderivative_latex(antideriv, expr)
            result_latex = rf"{anti_latex} + C"
            plain_result = f"{antideriv} + C"
            note = ""
            steps = build_steps(
                expr=expr,
                mode="indefinite",
                status=status,
                antiderivative=antideriv,
            )

        plot_data = generate_plot_data(
            expr=expr,
            mode="indefinite",
            x_min=x_min,
            x_max=x_max,
            status=status,
        )

        return {
            "mode": "indefinite",
            "status": status,
            "status_label": status_label,
            "problem_latex": problem_latex,
            "result_latex": result_latex,
            "plain_result": plain_result,
            "numeric_approx": None,
            "note": note,
            "steps": steps,
            "plot": plot_data,
        }

    # ==================================================================
    # MODE 2: INTEGRAL TENTU
    # ==================================================================
    if lower is None or upper is None:
        raise ParseError("Batas bawah (a) dan batas atas (b) wajib diisi untuk integral tentu.")

    if lower == upper and lower in (sp.oo, -sp.oo):
        raise ParseError(
            "Batas bawah dan batas atas tidak boleh keduanya bernilai tak hingga yang sama."
        )

    # Kasus a == b (hingga)
    if lower == upper:
        sings_pt, _ = _find_interval_singularities(expr, lower, upper)
        if sings_pt:
            raise ParseError(
                f"Fungsi tidak terdefinisi pada titik batas x = {lower}."
            )
        steps = build_steps(
            expr=expr,
            mode="definite",
            status="success",
            definite_value=sp.Integer(0),
            numeric_str="0.000000",
            lower=lower,
            upper=upper,
        )
        plot_data = generate_plot_data(
            expr=expr,
            mode="definite",
            lower=lower,
            upper=upper,
            x_min=x_min,
            x_max=x_max,
            status="success",
            singularities=[],
        )
        return {
            "mode": "definite",
            "status": "success",
            "status_label": "Berhasil",
            "problem_latex": problem_latex,
            "result_latex": "0",
            "plain_result": "0",
            "numeric_approx": "0.000000",
            "note": "",
            "steps": steps,
            "plot": plot_data,
        }

    # Tentukan urutan interval [lo, hi] untuk pemeriksaan domain & singularitas
    try:
        lo, hi = (lower, upper) if lower < upper else (upper, lower)
    except TypeError:
        lo, hi = lower, upper

    # Periksa pelanggaran domain real (misal ln(x) atau sqrt(x) di bawah 0)
    domain_err = _check_real_domain_violation(expr, lo, hi)
    if domain_err:
        raise ParseError(domain_err)

    # Deteksi singularitas pada interval [lo, hi]
    sing_points, has_infinite_sings = _find_interval_singularities(expr, lo, hi)

    if has_infinite_sings:
        reason = (
            "Fungsi memiliki tak hingga banyak diskontinuitas (asimtot vertikal) "
            "pada rentang batas yang diberikan sehingga integralnya divergen."
        )
        steps = build_steps(
            expr=expr,
            mode="definite",
            status="divergent",
            lower=lower,
            upper=upper,
            singularities=[],
            reason=reason,
        )
        plot_data = generate_plot_data(
            expr=expr,
            mode="definite",
            lower=lower,
            upper=upper,
            x_min=x_min,
            x_max=x_max,
            status="divergent",
        )
        return {
            "mode": "definite",
            "status": "divergent",
            "status_label": "Divergen",
            "problem_latex": problem_latex,
            "result_latex": r"\text{Divergen}",
            "plain_result": "Divergen",
            "numeric_approx": None,
            "note": reason,
            "steps": steps,
            "plot": plot_data,
        }

    # Cek divergensi akibat pole di dalam interval (misal 1/x dari -1 ke 1)
    divergent_pole = _check_interior_pole_divergence(expr, lo, hi, sing_points)
    if divergent_pole is not None:
        reason = (
            f"Fungsi memiliki diskontinuitas tak hingga (asimtot vertikal) di x = {divergent_pole} "
            f"yang terletak di dalam interval [{lower}, {upper}]. Karena sub-integral di sekitar "
            f"x = {divergent_pole} menuju ±∞, maka integral tentu ini divergen."
        )
        steps = build_steps(
            expr=expr,
            mode="definite",
            status="divergent",
            lower=lower,
            upper=upper,
            singularities=[divergent_pole],
            reason=reason,
        )
        plot_data = generate_plot_data(
            expr=expr,
            mode="definite",
            lower=lower,
            upper=upper,
            x_min=x_min,
            x_max=x_max,
            status="divergent",
            singularities=sing_points,
        )
        return {
            "mode": "definite",
            "status": "divergent",
            "status_label": "Divergen",
            "problem_latex": problem_latex,
            "result_latex": r"\text{Divergen}",
            "plain_result": "Divergen",
            "numeric_approx": None,
            "note": reason,
            "steps": steps,
            "plot": plot_data,
        }

    # Hitung integral tentu simbolik (dan antiturunan untuk keperluan langkah)
    try:
        definite_val = sp.integrate(expr, (X_SYMBOL, lower, upper))
    except Exception as exc:
        raise ParseError(f"Gagal mengevaluasi integral tentu: {exc}") from exc

    antideriv: Optional[sp.Expr] = None
    try:
        cand_anti = sp.integrate(expr, X_SYMBOL)
        if not _has_non_elementary(cand_anti):
            antideriv = cand_anti
    except Exception:
        antideriv = None

    # Periksa apakah hasil divergen (oo, -oo, zoo, nan, AccumBounds)
    if _is_divergent_value(definite_val):
        if isinstance(definite_val, sp.AccumBounds):
            reason = (
                "Fungsi terus berosilasi saat mendekati batas tak hingga sehingga "
                "limit integralnya tidak menuju satu nilai tertentu (divergen)."
            )
        elif sing_points:
            reason = (
                f"Integral tak wajar di sekitar titik singularitas x = {sing_points[0]} "
                "menuju tak hingga sehingga integral ini divergen."
            )
        else:
            reason = (
                "Luas daerah di bawah kurva tumbuh tanpa batas menuju tak hingga (±∞) "
                "pada interval yang diberikan sehingga integral ini divergen."
            )

        steps = build_steps(
            expr=expr,
            mode="definite",
            status="divergent",
            lower=lower,
            upper=upper,
            singularities=sing_points,
            reason=reason,
        )
        plot_data = generate_plot_data(
            expr=expr,
            mode="definite",
            lower=lower,
            upper=upper,
            x_min=x_min,
            x_max=x_max,
            status="divergent",
            singularities=sing_points,
        )
        return {
            "mode": "definite",
            "status": "divergent",
            "status_label": "Divergen",
            "problem_latex": problem_latex,
            "result_latex": r"\text{Divergen}",
            "plain_result": "Divergen",
            "numeric_approx": None,
            "note": reason,
            "steps": steps,
            "plot": plot_data,
        }

    # Cek jika hasil mengandung bilangan imajiner (pelanggaran domain real)
    if definite_val.has(sp.I):
        try:
            cval = complex(definite_val.evalf(20))
            if abs(cval.imag) > 1e-8:
                raise ParseError(
                    "Fungsi menghasilkan nilai kompleks pada sebagian interval batas. "
                    "Pastikan interval [a, b] berada pada domain real fungsi."
                )
        except ParseError:
            raise
        except Exception:
            pass

    # Cek apakah hasil tidak memiliki bentuk tertutup elementer (misal e^(-x^2) pada 0..1)
    if _has_non_elementary(definite_val):
        num_val = _evaluate_numeric(expr, lower, upper, exact_expr=definite_val)
        if num_val is None:
            # Jika numerik pun gagal, kemungkinan divergen di batas tak hingga
            reason = (
                "Integral tidak dapat dinyatakan dalam bentuk tertutup dan gagal "
                "konvergen secara numerik pada rentang yang diberikan."
            )
            steps = build_steps(
                expr=expr,
                mode="definite",
                status="divergent",
                lower=lower,
                upper=upper,
                singularities=sing_points,
                reason=reason,
            )
            plot_data = generate_plot_data(
                expr=expr,
                mode="definite",
                lower=lower,
                upper=upper,
                x_min=x_min,
                x_max=x_max,
                status="divergent",
                singularities=sing_points,
            )
            return {
                "mode": "definite",
                "status": "divergent",
                "status_label": "Divergen",
                "problem_latex": problem_latex,
                "result_latex": r"\text{Divergen}",
                "plain_result": "Divergen",
                "numeric_approx": None,
                "note": reason,
                "steps": steps,
                "plot": plot_data,
            }

        numeric_str = _format_numeric(num_val)
        has_special = not definite_val.has(sp.Integral)
        special_latex = to_latex(definite_val) if has_special else None
        result_latex = special_latex if special_latex else rf"\approx {numeric_str}"
        plain_result = f"≈ {numeric_str}" + (f" ({definite_val})" if has_special else "")
        note = (
            "Tidak ada bentuk tertutup elementer untuk antiturunan fungsi ini. "
            f"Nilai aproksimasi numerik dihitung secara akurat (≈ {numeric_str})."
        )
        steps = build_steps(
            expr=expr,
            mode="definite",
            status="no_closed_form",
            numeric_str=numeric_str,
            lower=lower,
            upper=upper,
            singularities=sing_points,
            special_latex=special_latex,
        )
        plot_data = generate_plot_data(
            expr=expr,
            mode="definite",
            lower=lower,
            upper=upper,
            x_min=x_min,
            x_max=x_max,
            status="no_closed_form",
            singularities=sing_points,
        )
        return {
            "mode": "definite",
            "status": "no_closed_form",
            "status_label": "Tidak ada bentuk tertutup",
            "problem_latex": problem_latex,
            "result_latex": result_latex,
            "plain_result": plain_result,
            "numeric_approx": numeric_str,
            "note": note,
            "steps": steps,
            "plot": plot_data,
        }

    # Kasus konvergen dengan bentuk tertutup simbolik!
    try:
        simplified_val = sp.simplify(definite_val)
    except Exception:
        simplified_val = definite_val

    num_val = _evaluate_numeric(expr, lower, upper, exact_expr=simplified_val)
    numeric_str = _format_numeric(num_val) if num_val is not None else None
    result_latex = to_latex(simplified_val)
    plain_result = (
        f"{simplified_val} (≈ {numeric_str})"
        if numeric_str is not None
        else str(simplified_val)
    )

    steps = build_steps(
        expr=expr,
        mode="definite",
        status="success",
        antiderivative=antideriv,
        definite_value=simplified_val,
        numeric_str=numeric_str,
        lower=lower,
        upper=upper,
        singularities=sing_points,
    )
    plot_data = generate_plot_data(
        expr=expr,
        mode="definite",
        lower=lower,
        upper=upper,
        x_min=x_min,
        x_max=x_max,
        status="success",
        singularities=sing_points,
    )

    return {
        "mode": "definite",
        "status": "success",
        "status_label": "Berhasil",
        "problem_latex": problem_latex,
        "result_latex": result_latex,
        "plain_result": plain_result,
        "numeric_approx": numeric_str,
        "note": "",
        "steps": steps,
        "plot": plot_data,
    }
