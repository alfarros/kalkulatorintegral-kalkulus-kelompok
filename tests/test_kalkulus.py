"""
Pengujian Kalkulator Kalkulus.

Setiap tes memuat: soal -> hasil yang diharapkan. Jalankan dengan:  pytest -v
Kesamaan ekspresi diperiksa secara simbolik (selisih disederhanakan = 0),
sehingga bentuk penulisan hasil tidak berpengaruh.
"""
import pytest
import sympy as sp

from core import calculus as c
from core.model import X, HitungError, InputError, KalkulusError
from core.parser import parse_fungsi, parse_konstanta
from core.plotting import buat_grafik

x = X
P, K = parse_fungsi, parse_konstanta


def sama(a, b) -> bool:
    """True bila dua ekspresi setara secara simbolik."""
    return sp.simplify(sp.sympify(a) - sp.sympify(b)) == 0


# ---------------------------------------------------------------------------
# 1-3. Turunan
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("soal, n, diharapkan", [
    ("x^2 + sin(x)", 1, 2 * x + sp.cos(x)),                       # 1. aturan jumlah, pangkat, sin
    ("x*e^x", 1, (x + 1) * sp.exp(x)),                            # 2. aturan perkalian
    ("sin(x)/x", 1, (x * sp.cos(x) - sp.sin(x)) / x**2),          # 3. aturan hasil bagi
    ("sin(x^2)", 1, 2 * x * sp.cos(x**2)),                        # 4. aturan rantai
    ("x^4", 2, 12 * x**2),                                        # 5. turunan ke-2
])
def test_turunan(soal, n, diharapkan):
    h = c.hitung_turunan(P(soal), n)
    assert sama(h.hasil, diharapkan)
    assert h.langkah, "langkah penyelesaian tidak boleh kosong"


def test_turunan_menyebut_aturan():
    assert any("perkalian" in a for a in c.hitung_turunan(P("x*e^x")).metode)
    assert any("hasil bagi" in a for a in c.hitung_turunan(P("sin(x)/x")).metode)
    assert any("rantai" in a for a in c.hitung_turunan(P("sin(x^2)")).metode)


# ---------------------------------------------------------------------------
# Integral tak tentu
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("soal, diharapkan", [
    ("x^2", x**3 / 3),                                  # rumus dasar
    ("x*e^x", (x - 1) * sp.exp(x)),                     # integral parsial
    ("2*x*e^(x^2)", sp.exp(x**2)),                      # substitusi
    ("1/(1+x^2)", sp.atan(x)),
])
def test_integral_tak_tentu(soal, diharapkan):
    h = c.hitung_integral_tak_tentu(P(soal))
    # antiturunan boleh berbeda konstanta -> bandingkan turunannya
    assert sama(sp.diff(h.hasil, x), sp.diff(diharapkan, x))
    assert h.langkah


def test_integral_menyebut_metode():
    assert any("parsial" in m.lower() for m in c.hitung_integral_tak_tentu(P("x*e^x")).metode)
    assert any("substitusi" in m.lower() for m in c.hitung_integral_tak_tentu(P("2*x*e^(x^2)")).metode)


def test_integral_tanpa_bentuk_tertutup():
    h = c.hitung_integral_tak_tentu(P("x^x"))
    assert h.hasil is None and h.peringatan


# ---------------------------------------------------------------------------
# Integral tentu
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("soal, a, b, diharapkan", [
    ("x^2", "0", "3", 9),
    ("sin(x)", "0", "pi", 2),
    ("e^(-x)", "0", "oo", 1),             # tak wajar, konvergen
    ("1/x^2", "1", "oo", 1),
    ("ln(x)", "0", "1", -1),              # singular di ujung, konvergen
    ("x^2", "3", "0", -9),                # batas terbalik
    ("abs(x)", "-1", "2", sp.Rational(5, 2)),
])
def test_integral_tentu(soal, a, b, diharapkan):
    h = c.hitung_integral_tentu(P(soal), K(a), K(b))
    assert sama(h.hasil, diharapkan)


def test_integral_tentu_divergen():
    h = c.hitung_integral_tentu(P("1/x"), K("0"), K("1"))
    assert h.hasil == sp.oo and h.peringatan            # divergen ke +oo
    h2 = c.hitung_integral_tentu(P("1/x"), K("-1"), K("1"))
    assert h2.hasil is None and h2.peringatan           # tak wajar divergen


def test_integral_tentu_numerik_bila_tak_ada_bentuk_tertutup():
    h = c.hitung_integral_tentu(P("x^x"), K("0"), K("1"))
    assert abs(float(h.hasil) - 0.7834305107) < 1e-6


# ---------------------------------------------------------------------------
# Limit
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("soal, a, arah, diharapkan", [
    ("(x^2-1)/(x-1)", "1", "dua", 2),                    # faktorisasi
    ("sin(x)/x", "0", "dua", 1),                         # L'Hopital
    ("(3x^2+2x)/(x^2+1)", "oo", "dua", 3),               # bagi pangkat tertinggi
    ("1/x", "0", "kanan", sp.oo),
    ("1/x", "0", "kiri", -sp.oo),
    ("(1+1/x)^x", "oo", "dua", sp.E),                    # bentuk 1^oo
    ("sqrt(x^2+x)-x", "oo", "dua", sp.Rational(1, 2)),   # oo - oo (sekawan)
    ("x*ln(x)", "0", "kanan", 0),                        # 0 * oo
])
def test_limit(soal, a, arah, diharapkan):
    h = c.hitung_limit(P(soal), K(a), arah)
    assert h.hasil == diharapkan or sama(h.hasil, diharapkan)
    assert h.langkah


def test_limit_dua_arah_tidak_ada():
    h = c.hitung_limit(P("1/x"), K("0"), "dua")
    assert h.hasil is None and h.peringatan
    h2 = c.hitung_limit(P("abs(x)/x"), K("0"), "dua")
    assert h2.hasil is None


def test_limit_di_luar_domain():
    # sqrt(x) tidak terdefinisi di kiri 0 -> limit dua arah tidak ada, kanan = 0
    assert c.hitung_limit(P("sqrt(x)"), K("0"), "dua").hasil is None
    assert c.hitung_limit(P("sqrt(x)"), K("0"), "kanan").hasil == 0
    with pytest.raises(HitungError):
        c.hitung_limit(P("ln(x)"), K("0"), "kiri")


# ---------------------------------------------------------------------------
# Evaluasi fungsi
# ---------------------------------------------------------------------------
def test_evaluasi():
    assert c.evaluasi_fungsi(P("x^2+1"), K("2")).hasil == 5
    assert sama(c.evaluasi_fungsi(P("sin(x)"), K("pi/6")).hasil, sp.Rational(1, 2))
    assert sama(c.evaluasi_fungsi(P("e^x"), K("1")).hasil, sp.E)


@pytest.mark.parametrize("soal, titik", [("1/x", "0"), ("ln(x)", "0"), ("x/(x-2)", "2")])
def test_evaluasi_tak_terdefinisi(soal, titik):
    with pytest.raises(HitungError):
        c.evaluasi_fungsi(P(soal), K(titik))


# ---------------------------------------------------------------------------
# Parser & penanganan error (tidak boleh crash / eval mentah)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("masukan", [
    "", "   ", "sin(x", "x+", "y^2", "foo(x)", "__import__('os').system('dir')",
    "x.__class__", "9^9^9", "x^5000", "(1,2)", "x!", "lambda", "a+b", "1/0",
])
def test_parser_menolak_input_berbahaya_atau_salah(masukan):
    with pytest.raises(InputError):
        P(masukan)


@pytest.mark.parametrize("masukan, diharapkan", [
    ("x^2", x**2), ("2x", 2 * x), ("e^x", sp.exp(x)), ("ln(x)", sp.log(x)),
    ("sin^2(x)", sp.sin(x) ** 2), ("x(x+1)", x * (x + 1)), ("0.5x", x / 2),
])
def test_parser_menerima_notasi_umum(masukan, diharapkan):
    assert sama(P(masukan), diharapkan)


def test_parser_konstanta():
    assert K("pi/2") == sp.pi / 2
    assert K("-oo") == -sp.oo
    with pytest.raises(InputError):
        K("x")
    with pytest.raises(InputError):
        K("abc")


def test_error_batas_dan_orde():
    with pytest.raises(InputError):
        c.hitung_integral_tentu(P("x"), sp.oo, K("1"))      # batas bawah +oo
    with pytest.raises(InputError):
        c.hitung_turunan(P("x"), 0)
    with pytest.raises(InputError):
        c.hitung_turunan(P("x"), 99)
    with pytest.raises(HitungError):                        # ln(x) tak terdefinisi di [-1, 1]
        c.hitung_integral_tentu(P("ln(x)"), K("-1"), K("1"))


def test_semua_error_adalah_kalkulus_error():
    for fn in (lambda: P("sin("), lambda: c.evaluasi_fungsi(P("1/x"), K("0")),
               lambda: c.hitung_limit(P("ln(x)"), K("0"), "kiri")):
        with pytest.raises(KalkulusError):
            fn()


# ---------------------------------------------------------------------------
# Grafik
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("soal", ["x^2", "1/x", "tan(x)", "sqrt(x)", "ln(x)", "sin(x)/x", "5", "e^(-x^2)", "abs(x)"])
def test_grafik_tidak_crash(soal):
    fig = buat_grafik(P(soal), -10, 10)
    assert len(fig.data) >= 1


def test_grafik_rentang_tidak_valid():
    with pytest.raises(InputError):
        buat_grafik(P("x"), 5, 5)
    with pytest.raises(InputError):
        buat_grafik(P("x"), 5, -5)


# ---------------------------------------------------------------------------
# Kualitas langkah: tidak ada karakter kontrol nyasar & LaTeX tidak kosong
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("hasil_fn", [
    lambda: c.hitung_turunan(P("x^3*sin(x)"), 2),
    lambda: c.hitung_integral_tak_tentu(P("x*e^x")),
    lambda: c.hitung_integral_tentu(P("1/x"), K("-1"), K("1")),
    lambda: c.hitung_limit(P("abs(x)/x"), K("0"), "dua"),
    lambda: c.hitung_limit(P("(1+1/x)^x"), K("oo"), "dua"),
    lambda: c.evaluasi_fungsi(P("sin(x)"), K("pi/6")),
])
def test_langkah_bersih(hasil_fn):
    h = hasil_fn()
    for lk in h.langkah:
        for teks in [lk.judul, lk.teks] + list(lk.rumus):
            assert not any(ch in teks for ch in "\x07\x08\x0b\x0c\r"), f"karakter kontrol di langkah: {lk.judul!r}"
