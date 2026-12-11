"""Validasi dan parsing ekspresi matematika secara aman menggunakan SymPy.

Modul ini TIDAK pernah menggunakan eval() mentah. Setiap input divalidasi melalui:
1. Pembatasan panjang dan karakter yang diizinkan.
2. Tokenisasi & whitelist simbol/fungsi matematika.
3. Pemeriksaan AST Python secara ketat (hanya node aritmetika/fungsi aman).
4. Parsing ke objek SymPy menggunakan sympy.sympify dengan locals terbatas.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from typing import Dict, List, Set, Tuple

import sympy as sp

# Variabel tunggal yang diizinkan pada kalkulator integral ini
X_SYMBOL = sp.Symbol("x", real=True)

# Whitelist fungsi matematika (semua 1 argumen, kecuali log boleh 1 atau 2 argumen)
ALLOWED_FUNCTIONS: Dict[str, object] = {
    "sin": sp.sin,
    "cos": sp.cos,
    "tan": sp.tan,
    "exp": sp.exp,
    "log": sp.log,
    "ln": sp.log,
    "sqrt": sp.sqrt,
}

# Whitelist variabel & konstanta matematika
ALLOWED_VALUES: Dict[str, object] = {
    "x": X_SYMBOL,
    "pi": sp.pi,
    "E": sp.E,
    "e": sp.E,
    "oo": sp.oo,
    "inf": sp.oo,
}

# Gabungan whitelist untuk sympy.sympify
ALLOWED_LOCALS: Dict[str, object] = {
    **ALLOWED_FUNCTIONS,
    **ALLOWED_VALUES,
}

# Batas keamanan untuk mencegah input ekstrem / DoS
MAX_EXPR_LENGTH = 200
MAX_BOUND_LENGTH = 60
MAX_AST_NODES = 120
MAX_EXPONENT_MAGNITUDE = 50
MAX_DERIVATIVE_ORDER = 5
VALID_DIRECTIONS = ("both", "left", "right")

# Pola karakter yang diizinkan setelah normalisasi unicode
ALLOWED_CHARS_RE = re.compile(r"^[a-zA-Z0-9+\-*/^().\s]+$")

# Tokenizer ekspresi matematika
TOKEN_SPEC = re.compile(
    r"\s*(?:(?P<NUMBER>\d+\.\d+|\d+|\.\d+)"
    r"|(?P<IDENT>[a-zA-Z]+)"
    r"|(?P<POWER>\*\*|\^)"
    r"|(?P<OP>[+\-*/])"
    r"|(?P<LPAREN>\()"
    r"|(?P<RPAREN>\)))"
)

ALLOWED_AST_NODES = (
    ast.Expression,
    ast.BinOp,
    ast.UnaryOp,
    ast.Call,
    ast.Name,
    ast.Constant,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.Pow,
    ast.UAdd,
    ast.USub,
    ast.Load,
)


class ParseError(ValueError):
    """Error validasi atau parsing ekspresi matematika dari pengguna."""


@dataclass(frozen=True)
class Token:
    kind: str
    value: str


def _normalize_text(raw: str) -> str:
    """Normalisasi simbol matematika unicode umum menjadi ASCII standar."""
    replacements = {
        "−": "-",
        "–": "-",
        "—": "-",
        "×": "*",
        "·": "*",
        "÷": "/",
        "∞": "oo",
        "π": "pi",
    }
    text = raw.strip()
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text


def _check_balanced_parens(text: str) -> None:
    """Memastikan tanda kurung buka dan tutup seimbang."""
    depth = 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                raise ParseError("Tanda kurung tutup ')' berlebih atau tidak berpasangan.")
    if depth != 0:
        raise ParseError("Tanda kurung buka '(' belum ditutup dengan ')'.")


def _tokenize(text: str) -> List[Token]:
    """Mengubah string ekspresi menjadi daftar token dan memvalidasi whitelist."""
    tokens: List[Token] = []
    pos = 0
    length = len(text)

    while pos < length:
        if text[pos].isspace():
            pos += 1
            continue
        match = TOKEN_SPEC.match(text, pos)
        if not match:
            raise ParseError(f"Karakter atau format tidak valid di dekat '{text[pos:pos + 10]}'.")
        kind = match.lastgroup
        value = match.group(kind)
        pos = match.end()

        if kind == "IDENT" and value not in ALLOWED_LOCALS:
            # Berikan pesan yang ramah jika pengguna lupa '*' atau '()'
            supported = "x, sin, cos, tan, exp, ln, log, sqrt, pi, e, oo"
            raise ParseError(
                f"Simbol atau fungsi '{value}' tidak dikenali. "
                f"Gunakan variabel dan fungsi yang didukung ({supported}), "
                f"serta pisahkan perkalian dengan '*' (misal x*sin(x))."
            )
        if kind == "POWER":
            value = "**"
        tokens.append(Token(kind=kind, value=value))

    if not tokens:
        raise ParseError("Ekspresi tidak boleh kosong.")

    return tokens


def _insert_implicit_multiplication(tokens: List[Token]) -> str:
    """Menyisipkan operator '*' pada perkalian implisit seperti 2x, e^(2x), (x+1)(x-1)."""
    output: List[str] = []

    for idx, curr in enumerate(tokens):
        if idx > 0:
            prev = tokens[idx - 1]
            prev_is_func = prev.kind == "IDENT" and prev.value in ALLOWED_FUNCTIONS
            prev_is_value = prev.kind == "IDENT" and prev.value in ALLOWED_VALUES

            # Fungsi harus langsung diikuti '('
            if prev_is_func and curr.kind != "LPAREN":
                raise ParseError(
                    f"Fungsi '{prev.value}' harus diikuti tanda kurung, "
                    f"misalnya {prev.value}(x)."
                )

            need_mul = False
            if prev.kind == "NUMBER" and curr.kind in ("IDENT", "LPAREN"):
                need_mul = True
            elif prev.kind == "RPAREN" and curr.kind in ("NUMBER", "IDENT", "LPAREN"):
                need_mul = True
            elif prev_is_value and curr.kind in ("NUMBER", "IDENT", "LPAREN"):
                need_mul = True

            if need_mul:
                output.append("*")

        output.append(curr.value)

    # Pastikan token terakhir bukan nama fungsi tanpa argumen
    last = tokens[-1]
    if last.kind == "IDENT" and last.value in ALLOWED_FUNCTIONS:
        raise ParseError(
            f"Fungsi '{last.value}' memerlukan argumen di dalam kurung, "
            f"misalnya {last.value}(x)."
        )

    return "".join(output)


def _validate_ast(expr_str: str) -> None:
    """Memvalidasi AST Python sebelum ekspresi diteruskan ke sympy.sympify."""
    try:
        tree = ast.parse(expr_str, mode="eval")
    except SyntaxError as exc:
        raise ParseError(
            "Sintaks ekspresi matematika tidak valid. Periksa operator dan tanda kurung."
        ) from exc

    node_count = 0
    for node in ast.walk(tree):
        node_count += 1
        if node_count > MAX_AST_NODES:
            raise ParseError("Ekspresi terlalu kompleks untuk diproses.")

        if not isinstance(node, ALLOWED_AST_NODES):
            raise ParseError("Struktur ekspresi mengandung operasi yang tidak diizinkan.")

        if isinstance(node, ast.Constant):
            if not isinstance(node.value, (int, float)) or isinstance(node.value, bool):
                raise ParseError("Hanya konstanta bilangan yang diizinkan.")

        elif isinstance(node, ast.Name):
            if node.id not in ALLOWED_LOCALS:
                raise ParseError(f"Simbol '{node.id}' tidak diizinkan.")

        elif isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in ALLOWED_FUNCTIONS:
                raise ParseError("Pemanggilan fungsi tidak valid atau tidak didukung.")
            if node.keywords:
                raise ParseError("Argumen bernama pada fungsi tidak didukung.")
            max_args = 2 if node.func.id == "log" else 1
            if not (1 <= len(node.args) <= max_args):
                raise ParseError(
                    f"Fungsi '{node.func.id}' memerlukan {1 if max_args == 1 else '1 atau 2'} argumen."
                )

        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            # Cegah pangkat terlalu besar seperti 10^1000 atau 9^9^9
            if isinstance(node.right, ast.Constant) and isinstance(node.right.value, (int, float)):
                if abs(node.right.value) > MAX_EXPONENT_MAGNITUDE:
                    raise ParseError(
                        f"Nilai pangkat maksimal yang diizinkan adalah ±{MAX_EXPONENT_MAGNITUDE}."
                    )
            elif isinstance(node.right, ast.UnaryOp) and isinstance(node.right.operand, ast.Constant):
                if abs(node.right.operand.value) > MAX_EXPONENT_MAGNITUDE:
                    raise ParseError(
                        f"Nilai pangkat maksimal yang diizinkan adalah ±{MAX_EXPONENT_MAGNITUDE}."
                    )
            elif isinstance(node.right, ast.BinOp) and isinstance(node.right.op, ast.Pow):
                # Pangkat bertingkat konstanta seperti 9^9^9 berpotensi hang
                if not any(isinstance(n, ast.Name) and n.id == "x" for n in ast.walk(node.right)):
                    raise ParseError("Pangkat bertingkat konstanta terlalu besar untuk diproses.")


def _safe_preprocess(raw: str, max_length: int, field_label: str) -> str:
    """Pipeline normalisasi, validasi karakter/token, dan validasi AST."""
    if not isinstance(raw, str) or not raw.strip():
        raise ParseError(f"{field_label} tidak boleh kosong.")

    text = _normalize_text(raw)
    if len(text) > max_length:
        raise ParseError(f"{field_label} terlalu panjang (maksimal {max_length} karakter).")

    if not ALLOWED_CHARS_RE.match(text):
        raise ParseError(
            f"{field_label} mengandung karakter yang tidak diizinkan. "
            "Gunakan huruf, angka, operator (+, -, *, /, ^), dan tanda kurung."
        )

    _check_balanced_parens(text)
    tokens = _tokenize(text)
    processed = _insert_implicit_multiplication(tokens)
    _validate_ast(processed)
    return processed


def parse_expression(raw_expr: str) -> sp.Expr:
    """Mem-parsing input fungsi f(x) menjadi ekspresi SymPy yang valid dan aman."""
    processed = _safe_preprocess(raw_expr, MAX_EXPR_LENGTH, "Fungsi f(x)")

    try:
        expr = sp.sympify(processed, locals=ALLOWED_LOCALS, evaluate=True)
    except Exception as exc:
        raise ParseError(
            "Gagal memahami ekspresi f(x). Pastikan penulisan matematika sudah benar."
        ) from exc

    if not isinstance(expr, sp.Basic):
        raise ParseError("Ekspresi f(x) tidak menghasilkan bentuk matematika yang valid.")

    # Pastikan hanya variabel x yang muncul
    extra_symbols: Set[sp.Symbol] = expr.free_symbols - {X_SYMBOL}
    if extra_symbols:
        names = ", ".join(sorted(str(s) for s in extra_symbols))
        raise ParseError(f"Hanya variabel x yang didukung (ditemukan: {names}).")

    # Tolak tak hingga atau NaN langsung di dalam fungsi f(x)
    if expr.has(sp.oo, -sp.oo, sp.zoo, sp.nan):
        raise ParseError(
            "Fungsi f(x) tidak boleh mengandung tak hingga (oo) atau pembagian dengan nol."
        )

    return expr


def parse_bound(raw_bound: str, label: str = "Batas integral") -> sp.Expr:
    """Mem-parsing batas bawah (a) atau batas atas (b) termasuk -oo, +oo, pi, e."""
    processed = _safe_preprocess(raw_bound, MAX_BOUND_LENGTH, label)

    try:
        bound = sp.sympify(processed, locals=ALLOWED_LOCALS, evaluate=True)
    except Exception as exc:
        raise ParseError(
            f"{label} tidak valid. Gunakan angka, konstanta (pi, e), atau -oo / +oo."
        ) from exc

    if bound.free_symbols:
        raise ParseError(f"{label} harus berupa konstanta dan tidak boleh mengandung variabel x.")

    if bound in (sp.nan, sp.zoo):
        raise ParseError(f"{label} menghasilkan nilai tidak terdefinisi.")

    if bound not in (sp.oo, -sp.oo):
        # Pastikan batas bernilai real
        try:
            numeric_val = complex(bound.evalf())
            if abs(numeric_val.imag) > 1e-10:
                raise ParseError(f"{label} harus berupa bilangan real.")
        except ParseError:
            raise
        except Exception as exc:
            raise ParseError(f"{label} tidak dapat dievaluasi sebagai bilangan real.") from exc

    return bound


def to_latex(expr: sp.Expr) -> str:
    """Mengonversi ekspresi SymPy ke LaTeX rapi dengan notasi ln(x) dan arctan(x)."""
    if expr == sp.oo:
        return r"\infty"
    if expr == -sp.oo:
        return r"-\infty"
    return sp.latex(expr, ln_notation=True, inv_trig_style="full")


def build_integral_latex(
    expr: sp.Expr,
    mode: str = "indefinite",
    lower: sp.Expr | None = None,
    upper: sp.Expr | None = None,
) -> str:
    """Membentuk representasi LaTeX lengkap untuk soal integral."""
    body = to_latex(expr)
    # Tambahkan tanda kurung jika integran berupa penjumlahan/pengurangan
    if expr.is_Add:
        body = rf"\left({body}\right)"

    if mode == "definite" and lower is not None and upper is not None:
        return rf"\int_{{{to_latex(lower)}}}^{{{to_latex(upper)}}} {body}\,dx"
    return rf"\int {body}\,dx"


def parse_order(raw_order: object) -> int:
    """Mem-parsing orde turunan (bilangan bulat 1..MAX_DERIVATIVE_ORDER, kosong = 1)."""
    text = "" if raw_order is None else str(raw_order).strip()
    if not text:
        return 1
    try:
        order = int(text)
    except ValueError as exc:
        raise ParseError(
            f"Orde turunan harus berupa bilangan bulat 1 sampai {MAX_DERIVATIVE_ORDER}."
        ) from exc
    if not 1 <= order <= MAX_DERIVATIVE_ORDER:
        raise ParseError(
            f"Orde turunan harus berupa bilangan bulat 1 sampai {MAX_DERIVATIVE_ORDER}."
        )
    return order


def parse_direction(raw_direction: object) -> str:
    """Mem-parsing arah limit: 'both' (dua sisi), 'left' (x→a⁻), atau 'right' (x→a⁺)."""
    text = "both" if raw_direction is None else str(raw_direction).strip().lower()
    if not text:
        text = "both"
    if text not in VALID_DIRECTIONS:
        raise ParseError("Arah limit harus 'both' (dua sisi), 'left' (kiri), atau 'right' (kanan).")
    return text


def build_derivative_latex(
    expr: sp.Expr,
    order: int = 1,
    point: sp.Expr | None = None,
) -> str:
    """Membentuk LaTeX soal turunan, misal d/dx[f(x)] atau d²/dx²[f(x)] |_{x=a}."""
    if order == 1:
        operator = r"\frac{d}{dx}"
    else:
        operator = rf"\frac{{d^{{{order}}}}}{{dx^{{{order}}}}}"
    latex_str = rf"{operator}\left[{to_latex(expr)}\right]"
    if point is not None:
        latex_str += rf"\Big|_{{x={to_latex(point)}}}"
    return latex_str


def build_limit_latex(
    expr: sp.Expr,
    point: sp.Expr | None = None,
    direction: str = "both",
) -> str:
    """Membentuk LaTeX soal limit, misal lim_{x→a⁺} f(x)."""
    target = to_latex(point) if point is not None else "a"
    suffix = ""
    if point not in (sp.oo, -sp.oo):
        suffix = {"left": "^{-}", "right": "^{+}"}.get(direction, "")
    body = to_latex(expr)
    if expr.is_Add:
        body = rf"\left({body}\right)"
    return rf"\lim_{{x \to {target}{suffix}}} {body}"


def preview_expression(
    raw_expr: str,
    mode: str = "indefinite",
    raw_lower: str = "",
    raw_upper: str = "",
    raw_order: str = "1",
    direction: str = "both",
) -> Tuple[bool, str, str]:
    """Menghasilkan preview LaTeX secara aman untuk rendering real-time di frontend.

    Mode: 'indefinite', 'definite', 'derivative', atau 'limit'. Untuk 'derivative' dan
    'limit', ``raw_lower`` dipakai sebagai titik a (opsional pada turunan).

    Mengembalikan tuple: (valid, latex_string, pesan_error_atau_kosong).
    """
    try:
        expr = parse_expression(raw_expr)
    except ParseError as exc:
        return False, "", str(exc)

    if mode == "derivative":
        try:
            order = parse_order(raw_order)
            point = (
                parse_bound(raw_lower, "Titik x = a")
                if raw_lower.strip()
                else None
            )
        except ParseError as exc:
            return False, "", str(exc)
        return True, build_derivative_latex(expr, order, point), ""

    if mode == "limit":
        try:
            dir_norm = parse_direction(direction)
            point = (
                parse_bound(raw_lower, "Titik x → a")
                if raw_lower.strip()
                else None
            )
        except ParseError as exc:
            return False, "", str(exc)
        return True, build_limit_latex(expr, point, dir_norm), ""

    if mode == "definite":
        lower_latex = "a"
        upper_latex = "b"
        if raw_lower.strip():
            try:
                lower_latex = to_latex(parse_bound(raw_lower, "Batas bawah (a)"))
            except ParseError as exc:
                return False, "", str(exc)
        if raw_upper.strip():
            try:
                upper_latex = to_latex(parse_bound(raw_upper, "Batas atas (b)"))
            except ParseError as exc:
                return False, "", str(exc)

        body = to_latex(expr)
        if expr.is_Add:
            body = rf"\left({body}\right)"
        return True, rf"\int_{{{lower_latex}}}^{{{upper_latex}}} {body}\,dx", ""

    return True, build_integral_latex(expr, mode="indefinite"), ""
