"""
Parser input yang aman.

Teks dari pengguna TIDAK PERNAH dikirim ke eval() mentah. Pengamanan berlapis:
  1. Batas panjang & daftar karakter yang diizinkan (whitelist).
  2. Semua nama (identifier) harus ada di daftar nama yang diizinkan.
  3. parse_expr dijalankan dengan global_dict kosong + local_dict terbatas
     (tidak ada __builtins__, tidak ada akses atribut).
  4. Pemeriksaan "bom pangkat" (mis. 9^9^9) sebelum ekspresi dievaluasi.
"""
from __future__ import annotations

import re

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

from .model import X, InputError, KalkulusError, jalankan_dengan_batas_waktu

MAKS_PANJANG = 200          # karakter
MAKS_PANGKAT = 1000         # pangkat numerik terbesar yang diterima

# Karakter yang diizinkan: angka, huruf, operator dasar, kurung, titik, koma, spasi.
_KARAKTER_OK = re.compile(r"^[0-9A-Za-z+\-*/^().,\s]+$")
# Identifier (nama) yang bukan bagian dari angka seperti 1e5 atau 2.5
_IDENTIFIER = re.compile(r"(?<![\w.])[A-Za-z][A-Za-z0-9]*")

# Fungsi & konstanta yang boleh dipakai pengguna.
_FUNGSI = {
    "sin": sp.sin, "cos": sp.cos, "tan": sp.tan,
    "cot": sp.cot, "sec": sp.sec, "csc": sp.csc,
    "asin": sp.asin, "acos": sp.acos, "atan": sp.atan, "acot": sp.acot,
    "arcsin": sp.asin, "arccos": sp.acos, "arctan": sp.atan, "arccot": sp.acot,
    "sinh": sp.sinh, "cosh": sp.cosh, "tanh": sp.tanh, "coth": sp.coth,
    "asinh": sp.asinh, "acosh": sp.acosh, "atanh": sp.atanh,
    "exp": sp.exp,
    "ln": sp.log,                       # ln(x)  = log natural
    "log": sp.log,                      # log(x) = log natural (log(x, b) = basis b)
    "log10": lambda u: sp.log(u, 10),
    "log2": lambda u: sp.log(u, 2),
    "sqrt": sp.sqrt, "cbrt": sp.cbrt,
    "abs": sp.Abs,
}
_KONSTANTA = {"pi": sp.pi, "e": sp.E}
# Hanya konstruktor yang dibutuhkan transformasi parser; __builtins__ dikosongkan.
_GLOBAL_AMAN = {
    "__builtins__": {},
    "Integer": sp.Integer, "Float": sp.Float, "Rational": sp.Rational,
    "Symbol": sp.Symbol, "Function": sp.Function,
    "Add": sp.Add, "Mul": sp.Mul, "Pow": sp.Pow,
}
_TAK_HINGGA = {"oo": sp.oo, "inf": sp.oo, "infinity": sp.oo, "infty": sp.oo}

# convert_xor harus berjalan sebelum implicit_multiplication_application
_TRANSFORMASI = (convert_xor,) + standard_transformations + (implicit_multiplication_application,)

CONTOH_FUNGSI = [
    "x^2 + sin(x)", "e^x", "ln(x)", "sqrt(x)", "x*e^x",
    "(x^2 - 1)/(x - 1)", "sin(x)/x", "1/(1+x^2)",
]


def _normalisasi(teks: str) -> str:
    """Rapikan simbol umum agar ramah pengguna (∞, ², ×, koma desimal)."""
    t = teks.strip()
    t = (t.replace("∞", "oo").replace("π", "pi").replace("×", "*")
           .replace("−", "-").replace("÷", "/").replace("²", "^2").replace("³", "^3"))
    return t


def _periksa_teks(t: str, nama_bidang: str, boleh_x: bool) -> None:
    """Validasi karakter, panjang, kurung, dan nama yang dipakai."""
    if not t:
        raise InputError(f"{nama_bidang} masih kosong. Silakan isi terlebih dahulu.")
    if len(t) > MAKS_PANJANG:
        raise InputError(f"{nama_bidang} terlalu panjang (maksimal {MAKS_PANJANG} karakter).")
    if not _KARAKTER_OK.match(t):
        salah = sorted({c for c in t if not _KARAKTER_OK.match(c)})
        raise InputError(
            f"{nama_bidang} mengandung karakter yang tidak didukung: "
            f"{' '.join(repr(c) for c in salah)}. "
            "Gunakan angka, huruf, + - * / ^ ( ) dan titik desimal."
        )
    if re.search(r"\.[A-Za-z_]", t):
        raise InputError(f"{nama_bidang} tidak boleh memakai akses atribut (tanda titik diikuti huruf).")
    # Kurung harus seimbang
    kedalaman = 0
    for c in t:
        kedalaman += (c == "(") - (c == ")")
        if kedalaman < 0:
            break
    if kedalaman != 0:
        raise InputError(f"{nama_bidang}: tanda kurung tidak seimbang. Periksa jumlah '(' dan ')'.")

    diizinkan = set(_FUNGSI) | set(_KONSTANTA)
    if boleh_x:
        diizinkan.add("x")
    else:
        diizinkan |= set(_TAK_HINGGA)
    for nama in _IDENTIFIER.findall(t):
        if nama in diizinkan:
            continue
        if len(nama) == 1 and nama.isalpha() and nama != "e":
            if nama == "x" and not boleh_x:
                raise InputError(f"{nama_bidang} harus berupa bilangan/konstanta, tidak boleh memuat variabel x.")
            raise InputError(
                f"Variabel '{nama}' tidak didukung: aplikasi ini hanya menerima satu variabel, yaitu x."
            )
        if not boleh_x:
            raise InputError(
                f"Nama '{nama}' tidak dikenali di {nama_bidang.lower()}. Isi dengan angka atau konstanta, "
                "mis. 2, -1.5, pi/2, sqrt(2), e, atau oo / -oo untuk tak hingga."
            )
        raise InputError(
            f"Nama '{nama}' tidak dikenali di {nama_bidang.lower()}. "
            "Fungsi yang tersedia: sin, cos, tan, cot, sec, csc, asin, acos, atan, sinh, cosh, tanh, "
            "exp, ln, log, log10, sqrt, abs; konstanta: pi, e. "
            "Jika maksudnya perkalian, tulis tanda * (mis. 2*x, bukan 2x lalu huruf menempel)."
        )


def _periksa_bom_pangkat(ekspresi: sp.Basic) -> None:
    """Tolak pangkat numerik raksasa (mis. 9^9^9) agar tidak menghabiskan memori."""
    for node in sp.preorder_traversal(ekspresi):
        if isinstance(node, sp.Pow):
            eksp = node.exp
            if eksp.is_number:
                try:
                    nilai = abs(complex(sp.N(eksp, 15)))
                except (TypeError, ValueError, OverflowError):
                    nilai = float("inf")
                if nilai > MAKS_PANGKAT:
                    raise InputError(
                        f"Pangkat terlalu besar (> {MAKS_PANGKAT}). Perkecil pangkat pada fungsi."
                    )


def _parse(teks: str, nama_bidang: str, boleh_x: bool) -> sp.Expr:
    t = _normalisasi(teks)
    _periksa_teks(t, nama_bidang, boleh_x)

    lokal = dict(_FUNGSI)
    lokal.update(_KONSTANTA)
    if boleh_x:
        lokal["x"] = X
    else:
        lokal.update(_TAK_HINGGA)

    def _kerja():
        # evaluate=False -> pohon ekspresi dibangun dulu tanpa dihitung,
        # sehingga bisa diperiksa sebelum doit() melakukan evaluasi.
        mentah = parse_expr(
            t,
            local_dict=lokal,
            global_dict=_GLOBAL_AMAN,  # tanpa __builtins__ & tanpa nama lain
            transformations=_TRANSFORMASI,
            evaluate=False,
        )
        if not isinstance(mentah, sp.Basic):
            raise InputError(f"{nama_bidang} tidak dapat dibaca sebagai ekspresi matematika.")
        _periksa_bom_pangkat(mentah)
        hasil_eval = mentah.doit()
        # Desimal (mis. 0.5) diubah ke pecahan eksak (1/2) agar hasil simbolik rapi.
        return hasil_eval.xreplace({
            n: sp.Rational(str(n)) for n in hasil_eval.atoms(sp.Float)
        })

    try:
        hasil = jalankan_dengan_batas_waktu(_kerja, detik=5)
    except KalkulusError:
        raise
    except Exception as exc:  # noqa: BLE001 - semua galat parsing -> pesan ramah
        raise InputError(
            f"{nama_bidang} tidak valid: tidak dapat dibaca sebagai ekspresi matematika. "
            "Periksa penulisan, mis. 'x^2 + sin(x)'."
        ) from exc

    if not isinstance(hasil, sp.Expr):
        raise InputError(f"{nama_bidang} harus berupa ekspresi tunggal (bukan daftar/pasangan).")
    if hasil.has(sp.nan, sp.zoo):
        raise InputError(f"{nama_bidang} tidak terdefinisi (mengandung pembagian dengan nol atau bentuk tak tentu).")
    # Pastikan satu-satunya variabel bebas adalah x
    ekstra = hasil.free_symbols - {X}
    if ekstra:
        raise InputError("Hanya variabel x yang didukung.")
    return hasil


def parse_fungsi(teks: str) -> sp.Expr:
    """Ubah teks fungsi (mis. 'x^2 + sin(x)') menjadi ekspresi SymPy dalam x."""
    f = _parse(teks, "Fungsi", boleh_x=True)
    if f.has(sp.oo, -sp.oo):
        raise InputError("Fungsi tidak boleh memuat tak hingga (oo).")
    return f


def parse_konstanta(teks: str, nama_bidang: str = "Nilai") -> sp.Expr:
    """Ubah teks bilangan/konstanta (mis. '2', 'pi/2', '-oo') menjadi ekspresi SymPy."""
    nilai = _parse(teks, nama_bidang, boleh_x=False)
    if nilai.has(sp.I) or nilai.is_extended_real is False:
        raise InputError(f"{nama_bidang} harus berupa bilangan real.")
    return nilai
