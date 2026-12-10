"""
Logika kalkulus utama (tanpa Streamlit).

Fungsi publik (semuanya menerima ekspresi SymPy dalam variabel X dan
mengembalikan objek `Hasil`; kegagalan dilaporkan sebagai KalkulusError):

    hitung_turunan(f, n)
    hitung_integral_tak_tentu(f)
    hitung_integral_tentu(f, a, b)
    hitung_limit(f, a, arah)
    evaluasi_fungsi(f, x0)
"""
from __future__ import annotations

import functools

import sympy as sp
from sympy.calculus.util import continuous_domain

from .langkah_integral import langkah_integral_tak_tentu
from .langkah_limit import analisis_limit
from .langkah_turunan import buat_langkah_turunan
from .model import (
    X, Hasil, HitungError, InputError, KalkulusError, Langkah, jalankan_dengan_batas_waktu,
)

BATAS_WAKTU = 25.0     # detik per operasi
MAKS_ORDE = 10         # turunan ke-n maksimum


def _tex(e) -> str:
    return sp.latex(e)


def _aman(fungsi):
    """Dekorator: batas waktu + ubah semua galat tak terduga jadi pesan yang ramah."""

    @functools.wraps(fungsi)
    def bungkus(*args, **kwargs):
        try:
            return jalankan_dengan_batas_waktu(lambda: fungsi(*args, **kwargs), BATAS_WAKTU)
        except KalkulusError:
            raise
        except RecursionError as exc:
            raise HitungError("Ekspresi terlalu rumit untuk diproses (rekursi terlalu dalam).") from exc
        except ZeroDivisionError as exc:
            raise HitungError("Terjadi pembagian dengan nol saat menghitung.") from exc
        except NotImplementedError as exc:
            raise HitungError("SymPy belum mendukung operasi ini untuk bentuk fungsi tersebut.") from exc
        except (ValueError, TypeError, OverflowError, AttributeError, ArithmeticError) as exc:
            raise HitungError(
                f"Perhitungan gagal untuk fungsi ini ({type(exc).__name__}). "
                "Periksa kembali fungsi, batas, dan titik yang dimasukkan."
            ) from exc
        except Exception as exc:  # noqa: BLE001 - jaring pengaman terakhir: jangan sampai crash
            raise HitungError(
                f"Terjadi kesalahan tak terduga saat menghitung ({type(exc).__name__}). "
                "Coba sederhanakan fungsi."
            ) from exc

    return bungkus


def _berhingga(v) -> bool:
    return v is not None and v.is_finite is True and not v.has(sp.nan, sp.zoo, sp.oo, -sp.oo, sp.AccumBounds)


def _angka(v, digit: int = 10):
    """String pendekatan desimal untuk nilai SymPy (None bila tidak berlaku)."""
    try:
        n = sp.N(v, digit)
    except Exception:  # noqa: BLE001
        return None
    if n.has(sp.nan, sp.zoo) or (n.is_number and n.is_extended_real is False and n.has(sp.I) is False):
        return None
    return str(sp.N(v, digit))


# ==========================================================================
# 1) Turunan
# ==========================================================================
@_aman
def hitung_turunan(f: sp.Expr, n: int = 1) -> Hasil:
    if not isinstance(n, int) or n < 1:
        raise InputError("Orde turunan harus bilangan bulat ≥ 1.")
    if n > MAKS_ORDE:
        raise InputError(f"Orde turunan dibatasi maksimal {MAKS_ORDE}.")

    mentah = sp.diff(f, X, n)
    hasil = sp.simplify(mentah)
    langkah, aturan = buat_langkah_turunan(f, X, n, hasil)

    peringatan = []
    if f.has(sp.Abs):
        peringatan.append("Fungsi memuat nilai mutlak |·|: fungsi tidak terdiferensialkan di titik "
                          "tempat argumen mutlaknya bernilai 0 (grafik berujung runcing).")
    if hasil.has(sp.zoo, sp.nan):
        peringatan.append("Turunan tidak terdefinisi pada beberapa titik (mis. penyebut nol).")

    simbol = "" if n == 1 else rf"^{{{n}}}"
    persamaan = rf"\frac{{d{simbol}}}{{dx{simbol}}}\left[{_tex(f)}\right] = {_tex(hasil)}"
    return Hasil("Turunan", f, hasil, persamaan, langkah, peringatan, aturan,
                 info={"turunan": hasil, "orde": n})


# ==========================================================================
# 2) Integral tak tentu
# ==========================================================================
@_aman
def hitung_integral_tak_tentu(f: sp.Expr) -> Hasil:
    F, langkah, metode, _manual = langkah_integral_tak_tentu(f, X)
    peringatan = []
    if F is None:
        peringatan.append("Tidak ditemukan antiturunan dalam bentuk tertutup. Integral tentu dari fungsi ini "
                          "masih dapat dihitung secara numerik.")
        persamaan = rf"\int {_tex(f)}\,dx \;=\; \text{{(tidak ada bentuk tertutup)}}"
        return Hasil("Integral tak tentu", f, None, persamaan, langkah, peringatan, metode)
    if F.has(sp.log):
        peringatan.append("Catatan: $\\ln x$ pada hasil bermakna $\\ln|x|$ bila $x$ boleh bernilai negatif "
                          "(domain integran memuat $x<0$).")
    persamaan = rf"\int {_tex(f)}\,dx = {_tex(F)} + C"
    return Hasil("Integral tak tentu", f, F, persamaan, langkah, peringatan, metode,
                 info={"antiturunan": F})


# ==========================================================================
# 3) Integral tentu
# ==========================================================================
def _titik_diskontinu(f, batas_bawah, batas_atas):
    """Titik di [a,b] tempat f tidak kontinu / tidak terdefinisi (list, terurut).

    Lempar HitungError bila f tidak terdefinisi pada seluruh sub-interval.
    """
    try:
        interval = sp.Interval(batas_bawah, batas_atas)
        domain = continuous_domain(f, X, interval)
        selisih = interval - domain
    except Exception:  # noqa: BLE001 - SymPy tak mampu menganalisis domain
        return []
    if selisih == sp.S.EmptySet:
        return []
    if isinstance(selisih, sp.FiniteSet):
        return sorted(selisih.args, key=lambda t: float(t))
    # Ada interval utuh yang tidak terdefinisi
    raise HitungError(
        f"Fungsi tidak terdefinisi (di bilangan real) pada sebagian interval integrasi: {selisih}. "
        "Pilih batas yang berada di dalam domain fungsi."
    )


def _nilai_batas(F, titik, sisi):
    """Nilai F di `titik`; bila tak berhingga/tak terdefinisi dipakai limit sepihak."""
    if titik in (sp.oo, -sp.oo):
        return sp.limit(F, X, titik)
    try:
        v = F.subs(X, titik)
        if _berhingga(v):
            return v
    except Exception:  # noqa: BLE001
        pass
    return sp.limit(F, X, titik, dir=sisi)


@_aman
def hitung_integral_tentu(f: sp.Expr, a: sp.Expr, b: sp.Expr) -> Hasil:
    if a == sp.oo or b == -sp.oo:
        raise InputError("Batas tidak valid: batas bawah tidak boleh +∞ dan batas atas tidak boleh −∞.")
    if a == b:
        langkah = [Langkah("Batas sama", teks="Jika batas bawah = batas atas, panjang interval 0 sehingga integralnya 0.",
                           rumus=[rf"\int_{{{_tex(a)}}}^{{{_tex(b)}}} {_tex(f)}\,dx = 0"])]
        return Hasil("Integral tentu", f, sp.Integer(0),
                     rf"\int_{{{_tex(a)}}}^{{{_tex(b)}}} {_tex(f)}\,dx = 0", langkah, [], ["Batas sama"],
                     numerik="0", info={"a": a, "b": b})

    peringatan: list[str] = []
    tanda = 1
    bawah, atas = a, b
    if bool(a > b):
        bawah, atas, tanda = b, a, -1
        peringatan.append("Batas bawah lebih besar dari batas atas; dipakai sifat "
                          "$\\int_a^b f\\,dx = -\\int_b^a f\\,dx$.")

    soal = rf"\int_{{{_tex(a)}}}^{{{_tex(b)}}} {_tex(f)}\,dx"
    diskon = _titik_diskontinu(f, bawah, atas)
    F, langkah_tt, metode, _ = langkah_integral_tak_tentu(f, X)

    langkah: list[Langkah] = [Langkah("Tuliskan soal", rumus=[soal])]
    # Pakai langkah antiturunan, tanpa "tuliskan soal" & "verifikasi" bawaan
    langkah += [lk for lk in langkah_tt[1:] if lk.judul != "Verifikasi dengan turunan"]

    interior = [p for p in diskon if p not in (bawah, atas)]
    ujung_bermasalah = [p for p in diskon if p in (bawah, atas)]
    tak_wajar = bool(diskon) or bawah == -sp.oo or atas == sp.oo
    if tak_wajar:
        alasan = []
        if bawah == -sp.oo or atas == sp.oo:
            alasan.append("salah satu batas tak hingga")
        if diskon:
            alasan.append("fungsi tidak terdefinisi/tak kontinu di $x = " + ", ".join(_tex(p) for p in diskon) + "$")
        langkah.append(Langkah(
            "Periksa jenis integral", teks="Ini **integral tak wajar** karena " + " dan ".join(alasan) + ". "
            "Nilainya dihitung sebagai limit dari antiturunan pada setiap potongan interval."))
        metode = metode + ["Integral tak wajar (limit)"]

    # ---------- Tidak ada antiturunan tertutup: hampiri secara numerik ----------
    if F is None:
        nilai = sp.Integral(f, (X, a, b)).evalf()
        if not nilai.is_number or nilai.has(sp.nan, sp.zoo, sp.I):
            raise HitungError("Integral tentu ini tidak dapat dihitung secara numerik (mungkin divergen atau fungsi kompleks).")
        langkah.append(Langkah(
            "Hampiran numerik",
            teks="Karena tidak ada antiturunan elementer, nilai integral tentu dihitung secara numerik "
                 "(kuadratur numerik). Hasil berupa pendekatan, bukan nilai eksak.",
            rumus=[rf"{soal} \approx {_tex(nilai)}"]))
        peringatan.append("Hasil adalah pendekatan numerik (tidak ada bentuk tertutup).")
        if diskon:
            peringatan.append("Integran bermasalah di titik tertentu; keakuratan hampiran numerik tidak dijamin.")
        return Hasil("Integral tentu", f, nilai, rf"{soal} \approx {_tex(nilai)}", langkah, peringatan,
                     metode + ["Hampiran numerik"], numerik=str(nilai),
                     info={"a": a, "b": b, "antiturunan": None})

    # ---------- Teorema Dasar Kalkulus pada tiap potongan ----------
    titik = [bawah] + interior + [atas]
    potongan = []
    total = sp.Integer(0)
    for p, q in zip(titik[:-1], titik[1:]):
        atas_nilai = _nilai_batas(F, q, "-")
        bawah_nilai = _nilai_batas(F, p, "+")
        potongan.append((p, q, bawah_nilai, atas_nilai))
        total += atas_nilai - bawah_nilai

    langkah.append(Langkah(
        "Teorema Dasar Kalkulus",
        teks="Bila $F$ antiturunan dari $f$, maka nilai integral tentu = $F(\\text{atas}) - F(\\text{bawah})$. "
             "Konstanta $C$ tidak perlu dibawa karena saling menghilangkan saat dikurangkan.",
        rumus=[r"\int_{a}^{b} f(x)\,dx = F(b) - F(a)",
               rf"F(x) = {_tex(F)}"]))

    if len(potongan) == 1:
        p, q, lo, hi = potongan[0]
        rumus = [rf"{soal} = \Big[{_tex(F)}\Big]_{{{_tex(bawah)}}}^{{{_tex(atas)}}}"]
        if _berhingga(lo) and _berhingga(hi) and not tak_wajar:
            rumus += [rf"= \left({_tex(F.subs(X, atas))}\right) - \left({_tex(F.subs(X, bawah))}\right)"]
        else:
            rumus += [rf"= \lim_{{x \to {_tex(atas)}}} F(x) \;-\; \lim_{{x \to {_tex(bawah)}}} F(x)",
                      rf"= \left({_tex(hi)}\right) - \left({_tex(lo)}\right)"]
        langkah.append(Langkah("Substitusi batas atas dan bawah", rumus=rumus))
    else:
        rumus = []
        for p, q, lo, hi in potongan:
            rumus.append(rf"\int_{{{_tex(p)}}}^{{{_tex(q)}}} f\,dx = \lim F\Big|_{{{_tex(p)}^{{+}}}}^{{{_tex(q)}^{{-}}}}"
                         rf" = \left({_tex(hi)}\right) - \left({_tex(lo)}\right)")
        langkah.append(Langkah(
            "Pecah di titik tak kontinu",
            teks="Interval dipecah di titik-titik tak kontinu; tiap potongan dihitung dengan limit, lalu dijumlahkan. "
                 "Integral konvergen hanya jika **semua** potongan berhingga.",
            rumus=rumus))

    # ---------- Hasil, termasuk kasus divergen ----------
    if total.has(sp.nan, sp.zoo) or total.has(sp.AccumBounds):
        langkah.append(Langkah("Kesimpulan", teks="Hasil tidak terdefinisi: integral **divergen** (tidak ada)."))
        peringatan.append("Integral divergen (tidak konvergen ke bilangan berhingga).")
        return Hasil("Integral tentu", f, None, rf"{soal} \;\text{{divergen}}", langkah, peringatan, metode,
                     info={"a": a, "b": b, "antiturunan": F})
    total = sp.simplify(tanda * total)
    if total in (sp.oo, -sp.oo):
        langkah.append(Langkah("Kesimpulan",
                               teks="Nilainya membesar tanpa batas: integral **divergen** ke "
                                    + ("$+\\infty$" if total == sp.oo else "$-\\infty$") + ".",
                               rumus=[rf"{soal} = {_tex(total)}"]))
        peringatan.append("Integral divergen ke " + ("+∞" if total == sp.oo else "−∞") + ".")
        return Hasil("Integral tentu", f, total, rf"{soal} = {_tex(total)}", langkah, peringatan, metode,
                     info={"a": a, "b": b, "antiturunan": F})

    # Pengecekan silang numerik (menangkap kesalahan cabang log/akar pada antiturunan)
    if not diskon:
        try:
            pembanding = sp.Integral(f, (X, a, b)).evalf(15)
            nilai_total = complex(sp.N(total, 15))
            sel = abs(complex(pembanding) - nilai_total)
            if sel > 1e-6 * max(1.0, abs(nilai_total)):
                peringatan.append(
                    f"Peringatan: hasil eksak ({sp.N(total, 8)}) berbeda dengan integrasi numerik "
                    f"({sp.N(pembanding, 8)}). Nilai numerik dipakai."
                )
                total = pembanding
        except Exception:  # noqa: BLE001 - pengecekan opsional
            pass

    if tanda == -1:
        langkah.append(Langkah("Balik batas", teks="Karena batas bawah > batas atas, hasil dikalikan −1."))
    if not _berhingga(total) and not total.is_number:
        raise HitungError("Hasil integral tidak dapat ditentukan.")
    langkah.append(Langkah("Hasil akhir", rumus=[rf"{soal} = {_tex(total)}"]
                           + ([rf"\approx {_angka(total)}"] if _angka(total) and not total.is_Integer else [])))
    if tak_wajar:
        peringatan.append("Integral tak wajar ini konvergen.")
    return Hasil("Integral tentu", f, total, rf"{soal} = {_tex(total)}", langkah, peringatan, metode,
                 numerik=None if total.is_Integer else _angka(total), info={"a": a, "b": b, "antiturunan": F})


# ==========================================================================
# 4) Limit
# ==========================================================================
@_aman
def hitung_limit(f: sp.Expr, a: sp.Expr, arah: str = "dua") -> Hasil:
    if arah not in ("dua", "kiri", "kanan"):
        raise InputError("Arah limit harus 'dua', 'kiri', atau 'kanan'.")
    if a in (sp.oo, -sp.oo):
        arah_pakai = "dua"
    else:
        arah_pakai = arah
    hasil_dict = analisis_limit(f, X, a, arah_pakai)
    hasil = hasil_dict["hasil"]
    batas = _tex(a)
    if a in (sp.oo, -sp.oo):
        bawah = rf"x \to {batas}"
    elif arah == "kiri":
        bawah = rf"x \to {batas}^{{-}}"
    elif arah == "kanan":
        bawah = rf"x \to {batas}^{{+}}"
    else:
        bawah = rf"x \to {batas}"
    if hasil is None:
        persamaan = rf"\lim_{{{bawah}}} {_tex(f)} \;\text{{tidak ada}}"
    else:
        persamaan = rf"\lim_{{{bawah}}} {_tex(f)} = {_tex(hasil)}"
    numerik = None
    if hasil is not None and not hasil.is_Integer and _berhingga(hasil):
        numerik = _angka(hasil)
    return Hasil("Limit", f, hasil, persamaan, hasil_dict["langkah"], hasil_dict["peringatan"],
                 hasil_dict["metode"], numerik=numerik,
                 info={"a": a, "arah": arah, "kiri": hasil_dict.get("kiri"), "kanan": hasil_dict.get("kanan")})


# ==========================================================================
# 5) Evaluasi fungsi di titik
# ==========================================================================
@_aman
def evaluasi_fungsi(f: sp.Expr, x0: sp.Expr) -> Hasil:
    if x0 in (sp.oo, -sp.oo):
        raise InputError("Titik evaluasi harus bilangan real berhingga (untuk tak hingga gunakan fitur Limit).")
    nilai = f.subs(X, x0)
    simbol_sub = sp.Symbol(rf"\left({_tex(x0)}\right)")
    tersubstitusi = f.subs(X, simbol_sub)

    langkah = [
        Langkah("Tuliskan soal", rumus=[rf"f(x) = {_tex(f)},\qquad \text{{hitung }} f({_tex(x0)})"]),
        Langkah("Substitusi", teks="Ganti setiap $x$ dengan nilai titik evaluasi.",
                rumus=[rf"f({_tex(x0)}) = {_tex(tersubstitusi)}"]),
    ]
    if nilai.has(sp.zoo, sp.nan) or nilai in (sp.oo, -sp.oo) or nilai.has(sp.oo, -sp.oo):
        langkah.append(Langkah(
            "Hasil", teks="Substitusi menghasilkan pembagian dengan nol / bentuk tak terdefinisi, "
                          "sehingga $f$ **tidak terdefinisi** di titik ini.",
            rumus=[rf"f({_tex(x0)}) = {_tex(nilai)}"]))
        raise HitungError(
            f"f({x0}) tidak terdefinisi: substitusi menghasilkan pembagian dengan nol atau nilai tak hingga. "
            "Titik ini berada di luar domain fungsi."
        )
    sederhana = sp.simplify(nilai)
    peringatan = []
    if sederhana.has(sp.I) or sederhana.is_extended_real is False:
        peringatan.append("Hasil berupa bilangan kompleks (tidak real): titik tersebut berada di luar domain real fungsi.")
    langkah.append(Langkah("Sederhanakan", rumus=[rf"f({_tex(x0)}) = {_tex(sederhana)}"]
                           + ([rf"\approx {_angka(sederhana)}"] if _angka(sederhana) and not sederhana.is_Integer else [])))
    return Hasil("Evaluasi", f, sederhana, rf"f({_tex(x0)}) = {_tex(sederhana)}", langkah, peringatan,
                 ["Substitusi"], numerik=None if sederhana.is_Integer else _angka(sederhana),
                 info={"x0": x0, "y0": sederhana})
