"""Penyusunan langkah-langkah penyelesaian integral secara terstruktur.

Karena SymPy tidak selalu menyediakan jejak langkah simbolik secara eksplisit,
modul ini menganalisis struktur ekspresi integran dan menyusun langkah
penyelesaian layaknya tutor kalkulus:
  1. Identifikasi bentuk integral
  2. Metode penyelesaian (rumus dasar, substitusi, integral parsial, pecahan
     parsial, analisis kekonvergenan, atau aproksimasi numerik)
  3. Evaluasi batas (untuk integral tentu)
  4. Hasil akhir & catatan penting (konstanta C, divergensi, dsb.)
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

import sympy as sp

from core.parser import X_SYMBOL, build_integral_latex, to_latex


def _bound_plain(bound: Optional[sp.Expr]) -> str:
    """Format batas integral menjadi teks bacaan manusiawi (misal -∞, ∞, π)."""
    if bound is None:
        return ""
    if bound == sp.oo:
        return "∞"
    if bound == -sp.oo:
        return "-∞"
    return str(bound).replace("pi", "π").replace("oo", "∞")


def format_antiderivative_latex(
    antideriv: sp.Expr,
    integrand: sp.Expr,
) -> str:
    """Memformat antiturunan ke LaTeX, menggunakan ln|u| jika ln berasal dari 1/u."""
    formatted = antideriv
    # Jika integran asal tidak mengandung log/ln, ubah log(arg) menjadi log(|arg|)
    # kecuali arg sudah jelas selalu positif (misal x^2 + 1).
    if not integrand.has(sp.log) and formatted.has(sp.log):
        def _wrap_abs(log_expr: sp.Expr) -> sp.Expr:
            arg = log_expr.args[0]
            if arg.is_positive is True:
                return sp.log(arg)
            return sp.log(sp.Abs(arg))

        formatted = formatted.replace(lambda e: isinstance(e, sp.log), _wrap_abs)

    latex_str = to_latex(formatted)
    # Rapikan \ln{\left(\left|{...}\right| \right)} menjadi \ln\left|...\right|
    latex_str = re.sub(
        r"\\ln\{\\left\(\\left\|\{(.*?)\}\\right\|\s*\\right\)\}",
        r"\\ln\\left|\1\\right|",
        latex_str,
    )
    latex_str = re.sub(
        r"\\ln\{\\left\(\\left\|(.*?)\\right\|\s*\\right\)\}",
        r"\\ln\\left|\1\\right|",
        latex_str,
    )
    return latex_str


def _gather_lines(*lines: str) -> str:
    """Membungkus beberapa baris LaTeX dalam lingkungan gathered agar rapi di KaTeX."""
    valid = [ln for ln in lines if ln]
    if len(valid) <= 1:
        return valid[0] if valid else ""
    return r"\begin{gathered} " + r" \\ ".join(valid) + r" \end{gathered}"


def _classify_integrand_name(expr: sp.Expr) -> str:
    """Memberikan label singkat jenis fungsi f(x) dalam bahasa Indonesia."""
    if not expr.has(X_SYMBOL):
        return "fungsi konstanta"
    if expr.is_polynomial(X_SYMBOL):
        deg = sp.Poly(expr, X_SYMBOL).degree()
        if deg == 1:
            return "fungsi linear"
        if deg == 2:
            return "fungsi polinomial kuadrat"
        return f"fungsi polinomial berderajat {deg}"
    if expr.is_rational_function(X_SYMBOL):
        return "fungsi rasional"
    if expr.has(sp.exp) and not expr.has(sp.sin, sp.cos, sp.tan, sp.log):
        return "fungsi eksponensial"
    if expr.has(sp.sin, sp.cos, sp.tan) and not expr.has(sp.exp, sp.log):
        if expr.is_Mul and any(f.is_polynomial(X_SYMBOL) and f.has(X_SYMBOL) for f in expr.as_ordered_factors()):
            return "hasil kali fungsi aljabar dan trigonometri"
        return "fungsi trigonometri"
    if expr.has(sp.log):
        return "fungsi logaritma natural"
    if any(isinstance(n, sp.Pow) and n.exp == sp.Rational(1, 2) for n in sp.preorder_traversal(expr)):
        return "fungsi akar kuadrat (pangkat pecahan)"
    return "fungsi gabungan satu variabel"


def _strip_constant_factor(expr: sp.Expr) -> Tuple[sp.Expr, sp.Expr]:
    """Memisahkan faktor konstanta c dari c * g(x)."""
    coeff, rest = expr.as_independent(X_SYMBOL, as_Add=False)
    return coeff, rest


def _detect_basic_rule(expr: sp.Expr, antideriv: sp.Expr) -> Optional[Dict[str, Any]]:
    """Mendeteksi apakah integran dapat diselesaikan langsung dengan rumus dasar."""
    coeff, core = _strip_constant_factor(expr)
    has_coeff = coeff != 1
    anti_latex = format_antiderivative_latex(antideriv, expr)

    # 1. Konstanta
    if not expr.has(X_SYMBOL):
        c_lat = to_latex(expr)
        return {
            "title": "Terapkan rumus integral konstanta",
            "method": "Rumus Dasar",
            "description": (
                f"Karena integran berupa konstanta, gunakan aturan dasar "
                f"integral konstanta terhadap variabel x."
            ),
            "latex": rf"\int {c_lat}\,dx = {c_lat}\cdot x = {anti_latex}",
        }

    # 2. Bentuk 1/x
    if core == 1 / X_SYMBOL:
        latex_eq = (
            rf"\int {to_latex(expr)}\,dx = {to_latex(coeff)} \int \frac{{1}}{{x}}\,dx = {anti_latex}"
            if has_coeff
            else rf"\int \frac{{1}}{{x}}\,dx = {anti_latex}"
        )
        return {
            "title": "Terapkan rumus integral fungsi 1/x",
            "method": "Rumus Dasar",
            "description": (
                "Untuk pangkat n = -1, aturan pangkat biasa tidak berlaku karena "
                "pembagian dengan nol (n + 1 = 0). Gunakan rumus dasar logaritma natural."
            ),
            "latex": latex_eq,
        }

    # 3. Aturan pangkat x^n (termasuk x, x^2, sqrt(x), 1/x^2)
    if core == X_SYMBOL or (isinstance(core, sp.Pow) and core.base == X_SYMBOL and not core.exp.has(X_SYMBOL)):
        n = sp.Integer(1) if core == X_SYMBOL else core.exp
        if n != -1:
            n_lat = to_latex(n)
            extra = (
                f" dengan mengeluarkan faktor konstanta {to_latex(coeff)}"
                if has_coeff
                else ""
            )
            step_formula = (
                rf"{to_latex(coeff)} \cdot \frac{{x^{{{n_lat} + 1}}}}{{{n_lat} + 1}}"
                if has_coeff
                else rf"\frac{{x^{{{n_lat} + 1}}}}{{{n_lat} + 1}}"
            )
            return {
                "title": "Terapkan aturan pangkat (Power Rule)",
                "method": "Rumus Dasar",
                "description": (
                    f"Gunakan aturan pangkat ∫ xⁿ dx = xⁿ⁺¹ / (n + 1) untuk n = {n}{extra}."
                ),
                "latex": rf"\int {to_latex(expr)}\,dx = {step_formula} = {anti_latex}",
            }

    # 4. Trigonometri dasar sin(x), cos(x), tan(x)
    if core == sp.sin(X_SYMBOL):
        latex_eq = (
            rf"\int {to_latex(expr)}\,dx = {to_latex(coeff)}\int \sin(x)\,dx = {anti_latex}"
            if has_coeff
            else rf"\int \sin(x)\,dx = {anti_latex}"
        )
        return {
            "title": "Terapkan rumus dasar integral sinus",
            "method": "Rumus Dasar",
            "description": "Antiturunan dari sin(x) adalah -cos(x) karena turunan -cos(x) adalah sin(x).",
            "latex": latex_eq,
        }
    if core == sp.cos(X_SYMBOL):
        latex_eq = (
            rf"\int {to_latex(expr)}\,dx = {to_latex(coeff)}\int \cos(x)\,dx = {anti_latex}"
            if has_coeff
            else rf"\int \cos(x)\,dx = {anti_latex}"
        )
        return {
            "title": "Terapkan rumus dasar integral kosinus",
            "method": "Rumus Dasar",
            "description": "Antiturunan dari cos(x) adalah sin(x) karena turunan sin(x) adalah cos(x).",
            "latex": latex_eq,
        }
    if core == sp.tan(X_SYMBOL):
        return {
            "title": "Gunakan identitas tan(x) = sin(x)/cos(x) dan substitusi",
            "method": "Substitusi",
            "description": (
                "Tulis tan(x) sebagai sin(x)/cos(x), lalu misalkan u = cos(x) "
                "sehingga du = -sin(x) dx."
            ),
            "latex": (
                r"\int \tan(x)\,dx = \int \frac{\sin(x)}{\cos(x)}\,dx "
                rf"= -\int \frac{{du}}{{u}} = {anti_latex}"
            ),
        }

    # 5. Eksponensial dasar e^x
    if core == sp.exp(X_SYMBOL):
        latex_eq = (
            rf"\int {to_latex(expr)}\,dx = {to_latex(coeff)}\int e^{{x}}\,dx = {anti_latex}"
            if has_coeff
            else rf"\int e^{{x}}\,dx = {anti_latex}"
        )
        return {
            "title": "Terapkan rumus dasar integral eksponensial",
            "method": "Rumus Dasar",
            "description": "Fungsi eksponensial alami e^x memiliki sifat khusus: antiturunannya adalah e^x itu sendiri.",
            "latex": latex_eq,
        }

    # 6. Bentuk 1 / (a^2 + x^2), termasuk 1 / (1 + x^2)
    num, den = sp.fraction(sp.together(core))
    if not num.has(X_SYMBOL) and den.is_polynomial(X_SYMBOL):
        poly_den = sp.Poly(den, X_SYMBOL)
        if poly_den.degree() == 2:
            a2, b1, c0 = poly_den.all_coeffs()
            if b1 == 0 and a2.is_positive and c0.is_positive:
                if a2 == 1 and c0 == 1:
                    latex_eq = (
                        rf"\int {to_latex(expr)}\,dx = {to_latex(coeff)}\int \frac{{1}}{{1 + x^{{2}}}}\,dx = {anti_latex}"
                        if has_coeff
                        else rf"\int \frac{{1}}{{1 + x^{{2}}}}\,dx = {anti_latex}"
                    )
                    return {
                        "title": "Terapkan rumus dasar integral invers tangen (arctan)",
                        "method": "Rumus Dasar",
                        "description": (
                            "Bentuk 1/(1 + x²) merupakan turunan langsung dari fungsi "
                            "invers tangen arctan(x)."
                        ),
                        "latex": latex_eq,
                    }
                k = sp.sqrt(c0 / a2)
                return {
                    "title": "Terapkan rumus integral bentuk 1/(a² + x²)",
                    "method": "Rumus Dasar",
                    "description": (
                        "Gunakan rumus baku ∫ 1/(a² + x²) dx = (1/a)·arctan(x/a) "
                        f"dengan a = {to_latex(k)}."
                    ),
                    "latex": rf"\int {to_latex(expr)}\,dx = {anti_latex}",
                }

    return None


def _detect_linear_substitution(expr: sp.Expr, antideriv: sp.Expr) -> Optional[Dict[str, Any]]:
    """Mendeteksi substitusi linear u = a*x + b pada exp, sin, cos, tan, 1/(ax+b), (ax+b)^n."""
    coeff, core = _strip_constant_factor(expr)
    inner = None
    outer_name = ""
    outer_u_latex = ""

    if isinstance(core, sp.exp):
        inner = core.args[0]
        outer_name = "eksponensial"
        outer_u_latex = "e^{u}"
    elif isinstance(core, sp.sin):
        inner = core.args[0]
        outer_name = "sinus"
        outer_u_latex = r"\sin(u)"
    elif isinstance(core, sp.cos):
        inner = core.args[0]
        outer_name = "kosinus"
        outer_u_latex = r"\cos(u)"
    elif isinstance(core, sp.tan):
        inner = core.args[0]
        outer_name = "tangen"
        outer_u_latex = r"\tan(u)"
    elif isinstance(core, sp.Pow) and core.base.has(X_SYMBOL) and not core.exp.has(X_SYMBOL):
        inner = core.base
        exp_val = core.exp
        outer_name = "pangkat"
        outer_u_latex = r"\frac{1}{u}" if exp_val == -1 else rf"u^{{{to_latex(exp_val)}}}"

    if inner is None or inner == X_SYMBOL or not inner.is_polynomial(X_SYMBOL):
        return None

    poly_u = sp.Poly(inner, X_SYMBOL)
    if poly_u.degree() != 1:
        return None

    a_val = poly_u.all_coeffs()[0]
    u_lat = to_latex(inner)
    a_lat = to_latex(a_val)
    scale = sp.simplify(coeff / a_val)
    scale_lat = "" if scale == 1 else (r"-" if scale == -1 else rf"{to_latex(scale)}\,")
    anti_lat = format_antiderivative_latex(antideriv, expr)

    return {
        "title": "Gunakan metode substitusi (u-substitusi)",
        "method": "Substitusi",
        "description": (
            f"Integran merupakan komposisi fungsi {outer_name} dengan bentuk linear. "
            f"Misalkan u = {inner}, maka du/dx = {a_val} sehingga dx = du / ({a_val})."
        ),
        "latex": _gather_lines(
            rf"u = {u_lat},\quad du = {a_lat}\,dx \implies dx = \frac{{1}}{{{a_lat}}}\,du",
            rf"\int {to_latex(expr)}\,dx = {scale_lat}\int {outer_u_latex}\,du = {anti_lat}",
        ),
    }


def _detect_general_substitution(expr: sp.Expr, antideriv: sp.Expr) -> Optional[Dict[str, Any]]:
    """Mendeteksi u-substitusi umum bertipe k * g'(x) * h(g(x)), misal 2x*e^(x^2) atau x/(1+x^2)."""
    candidates: List[sp.Expr] = []

    # Kumpulkan kandidat sub-ekspresi u yang bukan sekadar x
    for node in sp.preorder_traversal(expr):
        if isinstance(node, (sp.exp, sp.sin, sp.cos, sp.tan, sp.log)):
            arg = node.args[0]
            if arg.has(X_SYMBOL) and arg != X_SYMBOL:
                candidates.append(arg)
        elif isinstance(node, sp.Pow) and node.base.has(X_SYMBOL) and node.base != X_SYMBOL:
            candidates.append(node.base)

    # Juga cek penyebut fungsi rasional (misal x/(1+x^2))
    _, den = sp.fraction(sp.together(expr))
    if den.has(X_SYMBOL) and den != X_SYMBOL and den != 1:
        candidates.append(den)

    u_sym = sp.Symbol("u", real=True)
    seen = set()
    for cand in candidates:
        if cand in seen:
            continue
        seen.add(cand)
        du_dx = sp.diff(cand, X_SYMBOL)
        if du_dx == 0:
            continue
        reduced = sp.simplify(expr / du_dx)
        try:
            in_u = sp.simplify(reduced.subs(cand, u_sym))
        except Exception:
            continue
        if not in_u.has(X_SYMBOL):
            u_lat = to_latex(cand)
            du_lat = to_latex(du_dx)
            in_u_lat = to_latex(in_u)
            anti_lat = format_antiderivative_latex(antideriv, expr)
            return {
                "title": "Gunakan metode substitusi (u-substitusi)",
                "method": "Substitusi",
                "description": (
                    f"Perhatikan bahwa turunan dari bagian dalam u = {cand} adalah "
                    f"du/dx = {du_dx}, yang menyederhanakan faktor lainnya pada integran."
                ),
                "latex": _gather_lines(
                    rf"u = {u_lat},\quad du = \left({du_lat}\right)dx",
                    rf"\int {to_latex(expr)}\,dx = \int {in_u_lat}\,du = {anti_lat}",
                ),
            }

    return None


def _detect_integration_by_parts(expr: sp.Expr, antideriv: sp.Expr) -> Optional[Dict[str, Any]]:
    """Mendeteksi integral parsial ∫ u dv = u·v - ∫ v du (aturan LIATE)."""
    anti_lat = format_antiderivative_latex(antideriv, expr)

    # Kasus klasik: ln(x) saja (u = ln(x), dv = dx)
    coeff, core = _strip_constant_factor(expr)
    if core == sp.log(X_SYMBOL):
        u_expr = sp.log(X_SYMBOL)
        du_expr = sp.diff(u_expr, X_SYMBOL)
        v_expr = X_SYMBOL
        prefix = "" if coeff == 1 else rf"{to_latex(coeff)}\left("
        suffix = "" if coeff == 1 else r"\right)"
        return {
            "title": "Gunakan metode integral parsial",
            "method": "Integral Parsial",
            "description": (
                "Gunakan rumus ∫ u dv = u·v - ∫ v du dengan memilih u = ln(x) "
                "dan dv = 1 dx (aturan LIATE: Logaritma diprioritaskan sebagai u)."
            ),
            "latex": _gather_lines(
                rf"u = \ln(x) \Rightarrow du = {to_latex(du_expr)}\,dx,\quad "
                rf"dv = dx \Rightarrow v = {to_latex(v_expr)}",
                rf"\int {to_latex(expr)}\,dx = {prefix}x\ln(x) - \int x \cdot \frac{{1}}{{x}}\,dx{suffix} = {anti_lat}",
            ),
        }

    # Kasus perkalian dua faktor berbeda kelas, misal x*sin(x), x*e^x, x*ln(x)
    if not expr.is_Mul:
        return None

    factors = [f for f in expr.as_ordered_factors() if f.has(X_SYMBOL)]
    if len(factors) != 2:
        return None

    def _liate_rank(f: sp.Expr) -> int:
        if f.has(sp.log):
            return 1  # Logaritma
        if f.has(sp.atan, sp.asin, sp.acos):
            return 2  # Invers trigonometri
        if f.is_polynomial(X_SYMBOL):
            return 3  # Aljabar
        if f.has(sp.sin, sp.cos, sp.tan):
            return 4  # Trigonometri
        if f.has(sp.exp):
            return 5  # Eksponensial
        return 6

    f1, f2 = factors
    r1, r2 = _liate_rank(f1), _liate_rank(f2)
    if r1 == r2 or r1 == 6 or r2 == 6:
        return None

    u_part, dv_part = (f1, f2) if r1 < r2 else (f2, f1)
    if coeff != 1:
        u_part = coeff * u_part

    du_part = sp.diff(u_part, X_SYMBOL)
    try:
        v_part = sp.integrate(dv_part, X_SYMBOL)
    except Exception:
        return None
    if v_part.has(sp.Integral):
        return None

    rem = sp.simplify(v_part * du_part)
    return {
        "title": "Gunakan metode integral parsial (aturan LIATE)",
        "method": "Integral Parsial",
        "description": (
            f"Integran berbentuk perkalian dua jenis fungsi berbeda. "
            f"Dengan aturan LIATE, pilih u = {u_part} dan dv = ({dv_part}) dx, "
            f"lalu terapkan rumus ∫ u dv = u·v - ∫ v du."
        ),
        "latex": _gather_lines(
            rf"u = {to_latex(u_part)} \Rightarrow du = {to_latex(du_part)}\,dx,\quad "
            rf"dv = {to_latex(dv_part)}\,dx \Rightarrow v = {to_latex(v_part)}",
            rf"\int {to_latex(expr)}\,dx = \left({to_latex(u_part)}\right)\left({to_latex(v_part)}\right)"
            rf" - \int \left({to_latex(rem)}\right)dx = {anti_lat}",
        ),
    }


def _detect_partial_fractions(expr: sp.Expr, antideriv: sp.Expr) -> Optional[Dict[str, Any]]:
    """Mendeteksi dekomposisi pecahan parsial untuk fungsi rasional P(x)/Q(x)."""
    if not expr.is_rational_function(X_SYMBOL) or expr.is_polynomial(X_SYMBOL):
        return None

    try:
        decomposed = sp.apart(expr, X_SYMBOL)
    except Exception:
        return None

    if decomposed == expr or not decomposed.is_Add:
        return None

    anti_lat = format_antiderivative_latex(antideriv, expr)
    return {
        "title": "Uraikan dengan metode pecahan parsial",
        "method": "Pecahan Parsial",
        "description": (
            "Faktorkan penyebut dan uraikan fungsi rasional menjadi jumlah pecahan "
            "yang lebih sederhana, lalu integralkan setiap suku satu per satu."
        ),
        "latex": _gather_lines(
            rf"{to_latex(expr)} = {to_latex(decomposed)}",
            rf"\int {to_latex(expr)}\,dx = \int \left({to_latex(decomposed)}\right)dx = {anti_lat}",
        ),
    }


def _build_antiderivative_steps(expr: sp.Expr, antideriv: sp.Expr) -> List[Dict[str, Any]]:
    """Menyusun langkah pencarian antiturunan berdasarkan pola fungsi."""
    steps: List[Dict[str, Any]] = []

    # 1. Coba linearitas jika ekspresi berupa penjumlahan/pengurangan beberapa suku
    if expr.is_Add:
        terms = list(expr.as_ordered_terms())
        split_latex = " + ".join(rf"\int \left({to_latex(t)}\right)dx" for t in terms)
        steps.append(
            {
                "title": "Gunakan sifat linearitas integral",
                "method": "Linearitas",
                "description": (
                    f"Pisahkan integral dari penjumlahan/pengurangan {len(terms)} suku "
                    "menjadi integral masing-masing suku secara terpisah."
                ),
                "latex": rf"\int \left({to_latex(expr)}\right)dx = {split_latex}",
            }
        )
        # Ringkas hasil integrasi per suku
        term_results = []
        for t in terms:
            t_anti = sp.integrate(t, X_SYMBOL)
            term_results.append(rf"\int \left({to_latex(t)}\right)dx = {format_antiderivative_latex(t_anti, t)}")
        steps.append(
            {
                "title": "Integralkan setiap suku dengan aturan dasar",
                "method": "Rumus Dasar",
                "description": (
                    "Terapkan aturan pangkat, konstanta, atau rumus fungsi dasar pada tiap suku, "
                    "kemudian gabungkan kembali hasilnya."
                ),
                "latex": _gather_lines(
                    *term_results,
                    rf"\text{{Gabungan: }} F(x) = {format_antiderivative_latex(antideriv, expr)}",
                ),
            }
        )
        return steps

    # 2. Coba detektor spesifik berurutan
    for detector in (
        _detect_basic_rule,
        _detect_linear_substitution,
        _detect_partial_fractions,
        _detect_integration_by_parts,
        _detect_general_substitution,
    ):
        detected = detector(expr, antideriv)
        if detected is not None:
            steps.append(detected)
            return steps

    # 3. Fallback umum jika teknik kombinasi lanjutan (Risch / gabungan)
    steps.append(
        {
            "title": "Tentukan antiturunan secara simbolik",
            "method": "Integrasi Simbolik",
            "description": (
                "Gunakan kombinasi aturan integrasi analitik (manipulasi aljabar/trigonometri "
                "dan aturan antiturunan) untuk memperoleh fungsi antiturunan F(x)."
            ),
            "latex": rf"F(x) = \int {to_latex(expr)}\,dx = {format_antiderivative_latex(antideriv, expr)}",
        }
    )
    return steps


def build_steps(
    expr: sp.Expr,
    mode: str,
    status: str,
    antiderivative: Optional[sp.Expr] = None,
    definite_value: Optional[sp.Expr] = None,
    numeric_str: Optional[str] = None,
    lower: Optional[sp.Expr] = None,
    upper: Optional[sp.Expr] = None,
    singularities: Optional[List[sp.Expr]] = None,
    reason: str = "",
    special_latex: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Menyusun seluruh rangkaian langkah penyelesaian bernomor untuk UI stepper."""
    raw_steps: List[Dict[str, Any]] = []
    integral_latex = build_integral_latex(expr, mode=mode, lower=lower, upper=upper)
    func_kind = _classify_integrand_name(expr)
    singularities = singularities or []

    # ------------------------------------------------------------------
    # LANGKAH 1: Selalu "Identifikasi bentuk integral"
    # ------------------------------------------------------------------
    if mode == "indefinite":
        raw_steps.append(
            {
                "title": "Identifikasi bentuk integral",
                "method": "Identifikasi",
                "description": (
                    f"Soal merupakan integral tak tentu terhadap variabel x dengan integran "
                    f"berupa {func_kind}. Tujuannya adalah mencari antiturunan umum F(x) "
                    "sehingga F'(x) = f(x)."
                ),
                "latex": integral_latex,
            }
        )
    else:
        is_improper_inf = lower in (sp.oo, -sp.oo) or upper in (sp.oo, -sp.oo)
        is_improper_sing = len(singularities) > 0
        jenis = (
            "integral tak wajar (improper integral)"
            if (is_improper_inf or is_improper_sing)
            else "integral tentu (definite integral)"
        )
        desc = (
            f"Soal merupakan {jenis} dari {func_kind} pada interval "
            f"[{_bound_plain(lower)}, {_bound_plain(upper)}] terhadap variabel x."
        )
        if is_improper_inf:
            desc += " Karena salah satu atau kedua batasnya tak hingga, evaluasi dilakukan menggunakan limit."
        elif is_improper_sing:
            pts = ", ".join(str(s) for s in singularities)
            desc += f" Terdeteksi titik singularitas (diskontinuitas) pada x = {pts}."
        raw_steps.append(
            {
                "title": "Identifikasi bentuk integral",
                "method": "Identifikasi",
                "description": desc,
                "latex": integral_latex,
            }
        )

    # ------------------------------------------------------------------
    # KASUS KHUSUS: Batas bawah == batas atas (terdefinisi)
    # ------------------------------------------------------------------
    if mode == "definite" and status == "success" and lower == upper:
        raw_steps.append(
            {
                "title": "Terapkan sifat batas integral sama",
                "method": "Sifat Integral Tentu",
                "description": (
                    "Jika batas bawah dan batas atas integral bernilai sama (a = b), "
                    "maka lebar interval adalah nol sehingga nilai integralnya pasti 0."
                ),
                "latex": rf"\int_{{{to_latex(lower)}}}^{{{to_latex(upper)}}} {to_latex(expr)}\,dx = 0",
            }
        )
        raw_steps.append(
            {
                "title": "Hasil akhir",
                "method": "Kesimpulan",
                "description": "Nilai integral tentu sama dengan 0 (aproksimasi numerik ≈ 0.000000).",
                "latex": rf"{integral_latex} = 0",
            }
        )
        return _number_steps(raw_steps)

    # ------------------------------------------------------------------
    # KASUS DIVERGEN
    # ------------------------------------------------------------------
    if status == "divergent":
        if singularities and lower not in (sp.oo, -sp.oo) and upper not in (sp.oo, -sp.oo):
            c = singularities[0]
            c_lat = to_latex(c)
            a_lat = to_latex(lower)
            b_lat = to_latex(upper)
            if lower < c < upper:
                split_lat = (
                    rf"\int_{{{a_lat}}}^{{{b_lat}}} {to_latex(expr)}\,dx = "
                    rf"\lim_{{t \to {c_lat}^{{-}}}} \int_{{{a_lat}}}^{{t}} {to_latex(expr)}\,dx + "
                    rf"\lim_{{s \to {c_lat}^{{+}}}} \int_{{s}}^{{{b_lat}}} {to_latex(expr)}\,dx"
                )
            else:
                split_lat = rf"\text{{Titik singularitas pada }} x = {c_lat} \in [{a_lat}, {b_lat}]"

            raw_steps.append(
                {
                    "title": "Analisis diskontinuitas & uji kekonvergenan",
                    "method": "Integral Tak Wajar",
                    "description": (
                        reason
                        or f"Fungsi memiliki asimtot vertikal di x = {c}. Integral tak wajar "
                        "harus dipecah di sekitar titik singularitas tersebut; jika salah satu "
                        "limit bernilai ±∞, maka keseluruhan integral divergen."
                    ),
                    "latex": split_lat,
                }
            )
        else:
            raw_steps.append(
                {
                    "title": "Uji kekonvergenan batas tak hingga",
                    "method": "Integral Tak Wajar",
                    "description": (
                        reason
                        or "Saat batas dihitung melalui proses limit, nilai integral tidak menuju "
                        "suatu bilangan real hingga (menuju ±∞ atau berosilasi tanpa batas)."
                    ),
                    "latex": rf"{integral_latex} \quad \text{{(tidak konvergen / divergen)}}",
                }
            )

        raw_steps.append(
            {
                "title": "Kesimpulan: Integral divergen",
                "method": "Divergen",
                "description": (
                    "Integral ini bersifat divergen sehingga tidak memiliki nilai numerik hingga. "
                    "Catatan: dalam kalkulus standar, integral divergen tidak disamakan dengan "
                    "Cauchy Principal Value."
                ),
                "latex": rf"{integral_latex} \;\; \text{{Divergen}}",
                "note": "Coba ubah interval batas agar tidak melewati titik asimtot atau batas tak hingga.",
            }
        )
        return _number_steps(raw_steps)

    # ------------------------------------------------------------------
    # KASUS TIDAK ADA BENTUK TERTUTUP ELEMENTER (misal e^(-x^2))
    # ------------------------------------------------------------------
    if status == "no_closed_form":
        raw_steps.append(
            {
                "title": "Analisis antiturunan elementer",
                "method": "Non-Elementer",
                "description": (
                    "Antiturunan dari fungsi ini tidak dapat dinyatakan sebagai kombinasi "
                    "hingga dari fungsi elementer (polinomial, trigonometri, eksponensial, "
                    "atau logaritma). Oleh karena itu, metode substitusi, integral parsial, "
                    "dan pecahan parsial tidak menghasilkan bentuk tertutup elementer."
                ),
                "latex": special_latex if special_latex else rf"{integral_latex} \;\; \text{{(non-elementer)}}",
                "note": (
                    "Representasi di atas melibatkan fungsi khusus (misalnya fungsi galat erf) "
                    "yang didefinisikan melalui integral itu sendiri."
                    if special_latex
                    else ""
                ),
            }
        )

        if mode == "definite" and numeric_str is not None:
            raw_steps.append(
                {
                    "title": "Hitung aproksimasi dengan metode numerik",
                    "method": "Aproksimasi Numerik",
                    "description": (
                        "Karena bentuk tertutup elementer tidak tersedia, nilai integral tentu "
                        "dihitung menggunakan kuadratur numerik adaptif presisi tinggi pada interval "
                        f"[{_bound_plain(lower)}, {_bound_plain(upper)}]."
                    ),
                    "latex": rf"{integral_latex} \approx {numeric_str}",
                }
            )
            raw_steps.append(
                {
                    "title": "Hasil akhir & catatan",
                    "method": "Kesimpulan",
                    "description": (
                        f"Diperoleh nilai aproksimasi numerik sebesar {numeric_str} (6 angka di belakang koma). "
                        "Grafik di bawah mengilustrasikan luas area terarsir yang dihitung."
                    ),
                    "latex": rf"{integral_latex} \approx {numeric_str}",
                    "note": "Nilai numerik dihitung dengan ketelitian tinggi dan dibulatkan ke 6 desimal.",
                }
            )
        else:
            raw_steps.append(
                {
                    "title": "Hasil akhir & catatan",
                    "method": "Kesimpulan",
                    "description": (
                        "Tidak ada bentuk tertutup elementer untuk integral tak tentu ini. "
                        "Gunakan mode Integral Tentu untuk mendapatkan nilai aproksimasi numerik "
                        "pada interval [a, b] tertentu."
                    ),
                    "latex": special_latex if special_latex else integral_latex,
                    "note": "Contoh klasik fungsi tanpa antiturunan elementer adalah e^(-x²) dan sin(x)/x.",
                }
            )
        return _number_steps(raw_steps)

    # ------------------------------------------------------------------
    # KASUS BERHASIL (INDEFINITE & DEFINITE KONVERGEN)
    # ------------------------------------------------------------------
    if antiderivative is not None:
        raw_steps.extend(_build_antiderivative_steps(expr, antiderivative))
    elif mode == "definite":
        # Kasus langka: integral tentu konvergen analitik tanpa antiturunan elementer (misal e^(-x^2) pada -oo..oo)
        raw_steps.append(
            {
                "title": "Evaluasi analitik integral tak wajar khusus",
                "method": "Integral Khusus",
                "description": (
                    "Meskipun integran tidak memiliki antiturunan elementer sederhana, "
                    "nilai integral tak wajarnya pada batas ini dapat diperoleh secara eksak "
                    "menggunakan teknik analisis lanjutan (seperti koordinat polar / fungsi Gamma)."
                ),
                "latex": rf"{integral_latex} = {to_latex(definite_value)}",
            }
        )

    if mode == "indefinite":
        final_anti = format_antiderivative_latex(antiderivative, expr)
        note_parts = ["Konstanta C ∈ ℝ mewakili seluruh keluarga antiturunan karena turunan konstanta adalah 0."]
        if expr == 1 / X_SYMBOL or (antiderivative is not None and not expr.has(sp.log) and antiderivative.has(sp.log)):
            note_parts.append("Tanda nilai mutlak pada ln|...| menjaga domain terdefinisi untuk nilai negatif.")
        raw_steps.append(
            {
                "title": "Hasil akhir & konstanta integrasi C",
                "method": "Kesimpulan",
                "description": (
                    "Tambahkan konstanta sembarang C pada antiturunan yang diperoleh untuk "
                    "menyatakan solusi umum integral tak tentu."
                ),
                "latex": rf"{integral_latex} = {final_anti} + C",
                "note": " ".join(note_parts),
            }
        )
    else:
        # Langkah evaluasi batas Teorema Dasar Kalkulus (jika ada antiturunan elementer)
        def_lat = to_latex(definite_value)
        if antiderivative is not None:
            anti_lat = format_antiderivative_latex(antiderivative, expr)
            a_lat = to_latex(lower)
            b_lat = to_latex(upper)
            if lower in (sp.oo, -sp.oo) or upper in (sp.oo, -sp.oo):
                # Evaluasi limit di batas tak hingga
                upper_lim = sp.limit(antiderivative, X_SYMBOL, upper) if upper in (sp.oo, -sp.oo) else antiderivative.subs(X_SYMBOL, upper)
                lower_lim = sp.limit(antiderivative, X_SYMBOL, lower) if lower in (sp.oo, -sp.oo) else antiderivative.subs(X_SYMBOL, lower)
                raw_steps.append(
                    {
                        "title": "Evaluasi batas tak hingga menggunakan limit",
                        "method": "Teorema Dasar Kalkulus",
                        "description": (
                            "Substitusikan batas atas dan batas bawah ke antiturunan F(x) "
                            "menggunakan definisi limit integral tak wajar."
                        ),
                        "latex": (
                            rf"\Big[{anti_lat}\Big]_{{{a_lat}}}^{{{b_lat}}} "
                            rf"= \left({to_latex(upper_lim)}\right) - \left({to_latex(lower_lim)}\right) = {def_lat}"
                        ),
                    }
                )
            else:
                try:
                    dir_upper = "-" if lower <= upper else "+"
                    dir_lower = "+" if lower <= upper else "-"
                    fb = sp.simplify(sp.limit(antiderivative, X_SYMBOL, upper, dir=dir_upper))
                    fa = sp.simplify(sp.limit(antiderivative, X_SYMBOL, lower, dir=dir_lower))
                    if fb.has(sp.I, sp.nan, sp.zoo) or fa.has(sp.I, sp.nan, sp.zoo):
                        eval_eq = rf"\Big[{anti_lat}\Big]_{{{a_lat}}}^{{{b_lat}}} = {def_lat}"
                    else:
                        eval_eq = (
                            rf"\Big[{anti_lat}\Big]_{{{a_lat}}}^{{{b_lat}}} "
                            rf"= \left({to_latex(fb)}\right) - \left({to_latex(fa)}\right) = {def_lat}"
                        )
                except Exception:
                    eval_eq = rf"\Big[{anti_lat}\Big]_{{{a_lat}}}^{{{b_lat}}} = {def_lat}"

                raw_steps.append(
                    {
                        "title": "Evaluasi batas dengan Teorema Dasar Kalkulus",
                        "method": "Teorema Dasar Kalkulus",
                        "description": (
                            f"Hitung F(b) - F(a) dengan mensubstitusikan batas atas b = {_bound_plain(upper)} "
                            f"dan batas bawah a = {_bound_plain(lower)} ke antiturunan F(x)."
                        ),
                        "latex": eval_eq,
                    }
                )

        # Langkah akhir integral tentu
        approx_part = rf" \approx {numeric_str}" if numeric_str is not None else ""
        note_text = (
            "Nilai positif menunjukkan area bersih lebih besar di atas sumbu-x, "
            "sedangkan nilai negatif menunjukkan area bersih lebih besar di bawah sumbu-x."
        )
        if lower not in (sp.oo, -sp.oo) and upper not in (sp.oo, -sp.oo) and lower > upper:
            note_text = (
                "Karena batas bawah lebih besar dari batas atas (a > b), hasil bertanda "
                "berlawanan sesuai sifat ∫ₐᵇ f(x) dx = -∫ᵇₐ f(x) dx."
            )

        raw_steps.append(
            {
                "title": "Hasil akhir & interpretasi",
                "method": "Kesimpulan",
                "description": (
                    f"Nilai eksak integral tentu adalah {definite_value}"
                    + (f" dengan aproksimasi desimal {numeric_str}." if numeric_str is not None else ".")
                ),
                "latex": rf"{integral_latex} = {def_lat}{approx_part}",
                "note": note_text,
            }
        )

    return _number_steps(raw_steps)


def _number_steps(steps: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Menambahkan nomor urut 1..N pada setiap langkah."""
    numbered: List[Dict[str, Any]] = []
    for idx, step in enumerate(steps, start=1):
        numbered.append(
            {
                "number": idx,
                "title": step.get("title", f"Langkah {idx}"),
                "method": step.get("method", ""),
                "description": step.get("description", ""),
                "latex": step.get("latex", ""),
                "note": step.get("note", ""),
            }
        )
    return numbered
