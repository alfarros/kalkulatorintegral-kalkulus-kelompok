"""
Langkah penyelesaian LIMIT.

Strategi (mengikuti urutan yang diajarkan di kelas):
  1. Periksa domain (apakah fungsi terdefinisi di sisi yang dituju).
  2. Substitusi langsung. Bila hasilnya bilangan berhingga -> selesai.
  3. Bila muncul bentuk tak tentu, kenali bentuknya:
        0/0, ∞/∞, 0·∞, ∞−∞, 1^∞, 0^0, ∞^0   (dan c/0 yang bukan bentuk tak tentu)
  4. Pilih metode: faktorisasi, bagi pangkat tertinggi, sekawan/penyamaan penyebut,
     L'Hôpital, atau logaritma (untuk bentuk berpangkat).
Hasil resmi selalu berasal dari sp.limit; penjelasan manual hanya dipakai bila nilainya
sama dengan hasil resmi. Jika tidak sama, ditampilkan penjelasan umum (metode deret SymPy).
"""
from __future__ import annotations

import sympy as sp

from .model import HitungError, Langkah

MAKS_KEDALAMAN = 3
MAKS_LHOPITAL = 4


# --------------------------------------------------------------------------
# Utilitas
# --------------------------------------------------------------------------
def _tex(e) -> str:
    return sp.latex(e)


def _tak_hingga(a) -> bool:
    return a in (sp.oo, -sp.oo)


def _lim_tex(a, sisi) -> str:
    """Bagian bawah \\lim: x \\to a^{+/-}."""
    if _tak_hingga(a) or sisi is None:
        return rf"x \to {_tex(a)}"
    return rf"x \to {_tex(a)}^{{{sisi}}}"


def _nama_bentuk(h) -> str:
    return {
        "0/0": r"\frac{0}{0}", "inf/inf": r"\frac{\infty}{\infty}", "0*inf": r"0\cdot\infty",
        "inf-inf": r"\infty-\infty", "1^inf": r"1^{\infty}", "0^0": r"0^{0}", "inf^0": r"\infty^{0}",
        "c/0": r"\frac{c}{0}",
    }.get(h, h)


def hitung_limit_sisi(f, x, a, sisi):
    """sp.limit yang aman; None bila gagal. sisi: '+', '-' atau None (utk a tak hingga)."""
    try:
        if _tak_hingga(a) or sisi is None:
            return sp.limit(f, x, a)
        return sp.limit(f, x, a, dir=sisi)
    except Exception:  # noqa: BLE001
        return None


def _t(v) -> str:
    """Teks polos untuk pesan peringatan (∞ bukan 'oo')."""
    if v == sp.oo:
        return "+∞"
    if v == -sp.oo:
        return "−∞"
    return str(v)


def _berhingga(v) -> bool:
    return v is not None and v.is_finite is True and not v.has(sp.nan, sp.zoo, sp.oo, -sp.oo, sp.AccumBounds)


def _nol(v) -> bool:
    return v is not None and v == 0


def _inf(v) -> bool:
    return v in (sp.oo, -sp.oo)


# --------------------------------------------------------------------------
# Pemeriksaan domain (agar limit sepihak ke daerah tak terdefinisi tidak "lolos")
# --------------------------------------------------------------------------
def terdefinisi_di_sisi(f, x, a, sisi) -> bool:
    """True bila f bernilai real di dekat a pada sisi yang dimaksud (cek numerik)."""
    if _tak_hingga(a):
        titik = [a * 10**3, a * 10**6]
    else:
        arah = 1 if sisi == "+" else -1
        titik = [a + arah * sp.Rational(1, 10**3), a + arah * sp.Rational(1, 10**6)]
    for t in titik:
        try:
            nilai = complex(sp.N(f.subs(x, t), 25))
        except (TypeError, ValueError, ZeroDivisionError, OverflowError):
            continue
        if nilai != nilai:  # NaN
            continue
        if abs(nilai.imag) > 1e-9 * max(1.0, abs(nilai.real)):
            return False
    return True


# --------------------------------------------------------------------------
# Klasifikasi bentuk
# --------------------------------------------------------------------------
def kenali_bentuk(f, x, a, sisi):
    """Kembalikan (kode_bentuk, info).

    kode: 'langsung' | '0/0' | 'inf/inf' | 'c/0' | '0*inf' | 'inf-inf'
          | '1^inf' | '0^0' | 'inf^0' | 'lain'
    info: dict dengan potongan ekspresi (pembilang, penyebut, dst.)
    """
    L = lambda e: hitung_limit_sisi(e, x, a, sisi)  # noqa: E731

    # Bentuk berpangkat u(x)^v(x): periksa dulu (SymPy menghitung 0**0 = 1, padahal tak tentu)
    if f.is_Pow and f.exp.has(x):
        b, e = f.as_base_exp()
        lb, le = L(b), L(e)
        if lb == 1 and _inf(le):
            return "1^inf", {"b": b, "e": e}
        if _nol(lb) and _nol(le):
            return "0^0", {"b": b, "e": e}
        if lb == sp.oo and _nol(le):
            return "inf^0", {"b": b, "e": e}

    try:
        v = f.subs(x, a)
    except Exception:  # noqa: BLE001
        v = sp.nan
    if _berhingga(v):
        return "langsung", {"nilai": v}

    # pecahan hanya dikenali pada perkalian / pangkat konstan (bukan u^v dengan v memuat x)
    n, d = (sp.fraction(sp.together(f))
            if f.is_Mul or (f.is_Pow and not f.exp.has(x)) else (f, sp.Integer(1)))
    if d != 1:
        ln, ld = L(n), L(d)
        if _nol(ln) and _nol(ld):
            return "0/0", {"n": n, "d": d}
        if _inf(ln) and _inf(ld):
            return "inf/inf", {"n": n, "d": d}
        if _nol(ld) and _berhingga(ln) and not _nol(ln):
            return "c/0", {"n": n, "d": d}

    if f.is_Mul and d == 1:
        fak = list(f.args)
        lim_fak = [L(g) for g in fak]
        if any(_nol(l) for l in lim_fak) and any(_inf(l) for l in lim_fak):
            nol = sp.Mul(*[g for g, l in zip(fak, lim_fak) if _nol(l)])
            tak = sp.Mul(*[g for g, l in zip(fak, lim_fak) if not _nol(l)])
            return "0*inf", {"a": nol, "b": tak}

    if f.is_Add:
        suku = list(f.args)
        lim_suku = [L(s) for s in suku]
        if sp.oo in lim_suku and -sp.oo in lim_suku:
            return "inf-inf", {"suku": suku}

    return "lain", {}


# --------------------------------------------------------------------------
# Mesin langkah
# --------------------------------------------------------------------------
class _Konteks:
    def __init__(self, x):
        self.x = x
        self.langkah: list[Langkah] = []
        self.metode: list[str] = []
        self.dua_arah = False   # True -> tanda sisi (+/-) tidak ditampilkan pada \lim

    def tambah(self, judul, level, teks="", rumus=None):
        self.langkah.append(Langkah(judul, teks, rumus or [], level))

    def pakai(self, nama):
        if nama not in self.metode:
            self.metode.append(nama)


def _selesaikan(ctx: _Konteks, f, a, sisi, level=0, kedalaman=0):
    """Selesaikan limit f dengan langkah manual. Kembalikan nilainya (atau None bila gagal)."""
    x = ctx.x
    LIM = rf"\lim_{{{_lim_tex(a, None if ctx.dua_arah else sisi)}}}"
    bentuk, info = kenali_bentuk(f, x, a, sisi)

    # ---- substitusi langsung -------------------------------------------------
    if bentuk == "langsung":
        v = info["nilai"]
        ctx.pakai("Substitusi langsung")
        ctx.tambah("Substitusi langsung", level,
                   f"Masukkan $x = {_tex(a)}$ ke fungsi. Hasilnya bilangan berhingga, "
                   "sehingga tidak ada bentuk tak tentu.",
                   [rf"{LIM} \left({_tex(f)}\right) = " + (
                       rf"{_tex(f.subs(x, a))} = " if _tex(f.subs(x, a)) != _tex(sp.simplify(v)) else "")
                    + rf"{_tex(sp.simplify(v))}"])
        return sp.simplify(v)

    if kedalaman >= MAKS_KEDALAMAN:
        return None

    # ---- tampilkan hasil substitusi / bentuk -----------------------------------
    nama = _nama_bentuk(bentuk)

    if bentuk in ("0/0", "inf/inf"):
        n, d = info["n"], info["d"]
        ctx.tambah("Cek bentuk tak tentu", level,
                   f"Substitusi langsung menghasilkan bentuk tak tentu $ {nama} $ "
                   "(pembilang dan penyebut sama-sama menuju "
                   + ("0" if bentuk == "0/0" else "tak hingga") + ").",
                   [rf"{LIM} \frac{{{_tex(n)}}}{{{_tex(d)}}} \;\to\; {nama}"])
        # a) faktorisasi (polinom, a berhingga, 0/0)
        if bentuk == "0/0" and not _tak_hingga(a) and n.is_polynomial(ctx.x) and d.is_polynomial(ctx.x):
            g = sp.cancel(n / d)
            ctx.pakai("Faktorisasi")
            ctx.tambah("Metode faktorisasi", level,
                       "Pembilang dan penyebut sama-sama punya faktor $(x - a)$ yang membuatnya nol. "
                       "Faktorkan, lalu coret faktor persekutuan (boleh dicoret karena $x \\neq a$ pada limit).",
                       [rf"\frac{{{_tex(n)}}}{{{_tex(d)}}} = \frac{{{_tex(sp.factor(n))}}}{{{_tex(sp.factor(d))}}} = {_tex(g)}"])
            return _selesaikan(ctx, g, a, sisi, level + 1, kedalaman + 1)
        # b) rasional di tak hingga: bagi dengan pangkat tertinggi
        if bentuk == "inf/inf" and _tak_hingga(a) and n.is_polynomial(ctx.x) and d.is_polynomial(ctx.x):
            return _rasional_tak_hingga(ctx, n, d, a, level)
        # c) L'Hôpital
        return _lhopital(ctx, n, d, a, sisi, level, kedalaman)

    if bentuk == "c/0":
        n, d = info["n"], info["d"]
        ctx.pakai("Analisis tanda (penyebut → 0)")
        v = hitung_limit_sisi(f, x, a, sisi)
        ctx.tambah("Bentuk c/0 (bukan bentuk tak tentu)", level,
                   "Pembilang menuju bilangan tak nol, sedangkan penyebut menuju 0. Nilai pecahan "
                   "membesar tanpa batas; tanda $+\\infty$ atau $-\\infty$ ditentukan oleh tanda "
                   "pembilang dan penyebut di sisi yang dituju.",
                   [rf"{LIM}\, {_tex(n)} = {_tex(hitung_limit_sisi(n, x, a, sisi))},\qquad "
                    rf"{LIM}\, {_tex(d)} = 0",
                    rf"{LIM} {_tex(f)} = {_tex(v)}"])
        return v

    if bentuk == "0*inf":
        p, q = info["a"], info["b"]
        ctx.tambah("Cek bentuk tak tentu", level,
                   "Satu faktor menuju 0 dan faktor lain menuju tak hingga: bentuk $0\\cdot\\infty$. "
                   "Ubah menjadi pecahan agar bisa memakai L'Hôpital.",
                   [rf"{LIM} {_tex(f)} \;\to\; 0\cdot\infty",
                    rf"{_tex(f)} = \frac{{{_tex(p)}}}{{1/\left({_tex(q)}\right)}}"])
        return _lhopital(ctx, p, 1 / q, a, sisi, level, kedalaman, tanda_bentuk=False)

    if bentuk == "inf-inf":
        suku = info["suku"]
        ctx.tambah("Cek bentuk tak tentu", level,
                   "Dua suku sama-sama menuju tak hingga dengan tanda berlawanan: bentuk $\\infty - \\infty$.",
                   [rf"{LIM} \left({_tex(f)}\right) \;\to\; \infty-\infty"])
        # (i) sekawan bila ada akar dan tepat dua suku
        ada_akar = any(isinstance(q, sp.Pow) and q.exp.is_Rational and not q.exp.is_Integer
                       for q in sp.preorder_traversal(f))
        if len(suku) == 2 and ada_akar:
            A, B = suku
            num = sp.expand(A**2 - B**2)
            den = A - B
            if num != 0 and den != 0:
                ctx.pakai("Kali sekawan")
                ctx.tambah("Kalikan dengan bentuk sekawan", level,
                           "Kalikan dan bagi dengan sekawan agar akar hilang: $(A+B)(A-B)=A^{2}-B^{2}$.",
                           [rf"A = {_tex(A)},\quad B = {_tex(B)}",
                            rf"{_tex(f)} = \frac{{({_tex(A)})^{{2}}-({_tex(B)})^{{2}}}}{{{_tex(A)}-({_tex(B)})}}"
                            rf" = \frac{{{_tex(num)}}}{{{_tex(den)}}}"])
                return _selesaikan(ctx, num / den, a, sisi, level + 1, kedalaman + 1)
        # (ii) samakan penyebut
        g = sp.together(f)
        if g != f:
            ctx.pakai("Samakan penyebut")
            ctx.tambah("Samakan penyebut", level, "Gabungkan menjadi satu pecahan.",
                       [rf"{_tex(f)} = {_tex(g)}"])
            return _selesaikan(ctx, g, a, sisi, level + 1, kedalaman + 1)
        return None

    if bentuk in ("1^inf", "0^0", "inf^0"):
        b, e = info["b"], info["e"]
        ctx.pakai("Logaritma (bentuk berpangkat)")
        h = sp.simplify(e * sp.log(b))
        ctx.tambah("Cek bentuk tak tentu", level,
                   f"Bentuk berpangkat menghasilkan ${nama}$. Misalkan $y = {_tex(f)}$ lalu ambil $\\ln$: "
                   "$\\ln y = (\\text{pangkat})\\cdot\\ln(\\text{basis})$. Hitung limit $\\ln y$, "
                   "lalu $y = e^{\\lim \\ln y}$.",
                   [rf"{LIM} {_tex(f)} \;\to\; {nama}",
                    rf"\ln y = {_tex(e)}\cdot\ln\left({_tex(b)}\right) = {_tex(h)}"])
        ctx.tambah("Hitung limit dari ln y", level + 1)
        L1 = _selesaikan(ctx, h, a, sisi, level + 2, kedalaman + 1)
        if L1 is None:
            return None
        hasil = sp.exp(L1)
        ctx.tambah("Kembalikan ke y", level + 1, "",
                   [rf"{LIM} y = e^{{{_tex(L1)}}} = {_tex(hasil)}"])
        return hasil

    return None


def _rasional_tak_hingga(ctx, n, d, a, level):
    """Limit fungsi rasional (polinom/polinom) untuk x → ±∞."""
    x = ctx.x
    pn, pd = sp.Poly(n, x), sp.Poly(d, x)
    dn, dd = pn.degree(), pd.degree()
    cn, cd = pn.LC(), pd.LC()
    ctx.pakai("Bagi dengan pangkat tertinggi")
    teks = (f"Derajat pembilang = {dn}, derajat penyebut = {dd}. Bagi pembilang dan penyebut dengan "
            f"$x^{{{dd}}}$ (pangkat tertinggi di penyebut); setiap suku $c/x^{{k}}$ dengan $k>0$ menuju 0.")
    if dn < dd:
        nilai, aturan = sp.Integer(0), "derajat pembilang < derajat penyebut ⇒ limit = 0"
    elif dn == dd:
        nilai, aturan = cn / cd, "derajat sama ⇒ limit = rasio koefisien pangkat tertinggi"
    else:
        tanda = sp.sign(cn / cd) * (sp.sign(a) ** (dn - dd))
        nilai = sp.oo if tanda > 0 else -sp.oo
        aturan = "derajat pembilang > derajat penyebut ⇒ limit tak hingga (tanda dari koefisien dan tanda x)"
    ctx.tambah("Bagi dengan pangkat tertinggi", level, teks,
               [rf"\frac{{{_tex(n)}}}{{{_tex(d)}}} = \frac{{{_tex(sp.expand(n / x**dd))}}}{{{_tex(sp.expand(d / x**dd))}}}",
                rf"\text{{{aturan}}}", rf"\lim_{{x \to {_tex(a)}}} \;= {_tex(nilai)}"])
    return nilai


def _lhopital(ctx, n, d, a, sisi, level, kedalaman, tanda_bentuk=True):
    """Terapkan aturan L'Hôpital berulang kali (maks. MAKS_LHOPITAL)."""
    x = ctx.x
    LIM = rf"\lim_{{{_lim_tex(a, None if ctx.dua_arah else sisi)}}}"
    ctx.pakai("Aturan L'Hôpital")
    for i in range(1, MAKS_LHOPITAL + 1):
        # turunkan, lalu sederhanakan pembilang & penyebut secara TERPISAH
        # (digabung jadi satu pecahan justru bisa membuat L'Hopital buntu)
        n1, d1 = sp.simplify(sp.diff(n, x)), sp.simplify(sp.diff(d, x))
        rasio = sp.simplify(n1 / d1)
        n2, d2 = n1, d1
        rumus = [r"\lim \frac{f}{g} = \lim \frac{f'}{g'}",
                 rf"{LIM} \frac{{{_tex(n)}}}{{{_tex(d)}}} = {LIM} \frac{{{_tex(n1)}}}{{{_tex(d1)}}}"]
        if _tex(rasio) != rf"\frac{{{_tex(n1)}}}{{{_tex(d1)}}}" and kenali_bentuk(rasio, x, a, sisi)[0] == "langsung":
            rumus.append(rf"= {LIM} {_tex(rasio)}")
        ctx.tambah(f"Aturan L'Hôpital (turunkan pembilang & penyebut){' - ke-' + str(i) if i > 1 else ''}", level,
                   "Karena bentuknya $\\frac{0}{0}$ atau $\\frac{\\infty}{\\infty}$, limit hasil bagi sama dengan "
                   "limit hasil bagi turunannya (syarat: kedua fungsi terdiferensialkan di sekitar titik)." if i == 1 else "",
                   rumus)
        ln2, ld2 = hitung_limit_sisi(n2, x, a, sisi), hitung_limit_sisi(d2, x, a, sisi)
        masih_tak_tentu = (_nol(ln2) and _nol(ld2)) or (_inf(ln2) and _inf(ld2))
        if masih_tak_tentu and kenali_bentuk(rasio, x, a, sisi)[0] == "langsung":
            masih_tak_tentu = False   # setelah dicoret/disederhanakan, bentuk tak tentu hilang
        if masih_tak_tentu and rasio.is_rational_function(x) and kedalaman < MAKS_KEDALAMAN:
            # hasil bagi turunan sudah berupa fungsi rasional: selesaikan dengan metode aljabar
            ctx.tambah("Sederhanakan hasil bagi turunan", level,
                       "Bentuk tak tentu masih tampak pada pembilang/penyebut terpisah, tetapi hasil bagi "
                       "setelah disederhanakan berupa fungsi rasional yang bisa diselesaikan secara aljabar.",
                       [rf"{LIM} \frac{{{_tex(n1)}}}{{{_tex(d1)}}} = {LIM} {_tex(rasio)}"])
            return _selesaikan(ctx, rasio, a, sisi, level + 1, kedalaman + 1)
        if not masih_tak_tentu:
            v = hitung_limit_sisi(rasio, x, a, sisi)
            if v is not None:
                ctx.tambah("Bentuk tak tentu sudah hilang", level,
                           "Pembilang dan penyebut hasil turunan tidak lagi sama-sama 0 atau tak hingga.",
                           [rf"{LIM} {_tex(rasio)} = {_tex(v)}"])
            return v
        n, d = n2, d2
    return None


# --------------------------------------------------------------------------
# Titik masuk
# --------------------------------------------------------------------------
_GENERIK = ("SymPy menghitung limit ini dengan algoritma Gruntz (ekspansi deret/asimtotik di sekitar "
            "titik). Penjelasan manual satu per satu tidak tersedia untuk bentuk ini, tetapi hasilnya "
            "tetap dihitung secara simbolik.")


def _sisi_dengan_langkah(ctx, f, a, sisi, level, benar):
    """Jalankan penjelasan manual; jika gagal/tidak cocok dengan `benar`, ganti dengan penjelasan umum."""
    awal = len(ctx.langkah)
    metode_awal = list(ctx.metode)
    try:
        v = _selesaikan(ctx, f, a, sisi, level)
        cocok = v is not None and benar is not None and (
            v == benar or (_berhingga(v) and _berhingga(benar) and sp.simplify(v - benar) == 0))
    except Exception:  # noqa: BLE001
        cocok = False
    if not cocok:
        del ctx.langkah[awal:]
        ctx.metode[:] = metode_awal
        ctx.pakai("Metode deret (SymPy)")
        LIM = rf"\lim_{{{_lim_tex(a, None if ctx.dua_arah else sisi)}}}"
        ctx.tambah("Hitung limit", level, _GENERIK, [rf"{LIM} {_tex(f)} = {_tex(benar)}"])


def analisis_limit(f, x, a, arah: str):
    """Hitung limit dengan langkah.

    arah: 'dua' | 'kiri' | 'kanan'  (diabaikan bila a = ±∞)

    Kembalikan dict:
        hasil   : nilai sympy, atau None bila limit tidak ada
        kiri/kanan : nilai limit sepihak (untuk a berhingga, mode dua arah)
        langkah, metode, peringatan
    """
    ctx = _Konteks(x)
    peringatan: list[str] = []
    infinit = _tak_hingga(a)

    if infinit:
        sisi_judul = None
        LIM = rf"\lim_{{x \to {_tex(a)}}}"
    elif arah == "kiri":
        LIM = rf"\lim_{{x \to {_tex(a)}^{{-}}}}"
    elif arah == "kanan":
        LIM = rf"\lim_{{x \to {_tex(a)}^{{+}}}}"
    else:
        LIM = rf"\lim_{{x \to {_tex(a)}}}"
    ctx.tambah("Tuliskan soal", 0, rumus=[rf"{LIM} {_tex(f)}"])

    # ---------------- a = ±∞ atau limit sepihak -----------------
    if infinit or arah in ("kiri", "kanan"):
        sisi = None if infinit else ("-" if arah == "kiri" else "+")
        if not terdefinisi_di_sisi(f, x, a, sisi):
            where = "untuk $x$ menuju " + _tex(a) if infinit else \
                f"di sisi {'kiri' if sisi == '-' else 'kanan'} dari $x={_tex(a)}$"
            raise HitungError(
                f"Fungsi tidak terdefinisi pada bilangan real {where.replace('$', '')} "
                "(hasilnya bilangan kompleks atau di luar domain), sehingga limit ini tidak bermakna di bilangan real."
            )
        benar = hitung_limit_sisi(f, x, a, sisi)
        if benar is None:
            raise HitungError("SymPy tidak berhasil menghitung limit ini. Coba bentuk fungsi yang lebih sederhana.")
        if isinstance(benar, sp.AccumBounds) or benar.has(sp.AccumBounds):
            ctx.tambah("Fungsi berosilasi", 0,
                       "Nilai fungsi terus berosilasi (tidak mendekati satu bilangan), sehingga limitnya tidak ada.")
            return dict(hasil=None, langkah=ctx.langkah, metode=["Analisis osilasi"],
                        peringatan=["Fungsi berosilasi di sekitar titik tersebut; limit tidak ada."],
                        kiri=None, kanan=None)
        _sisi_dengan_langkah(ctx, f, a, sisi, 0, benar)
        if _inf(benar):
            peringatan.append("Limit divergen ke " + ("+∞" if benar == sp.oo else "−∞") +
                              " (tidak ada sebagai bilangan real, tetapi arah divergensinya jelas).")
        return dict(hasil=benar, langkah=ctx.langkah, metode=ctx.metode, peringatan=peringatan,
                    kiri=None, kanan=None)

    # ---------------- limit dua arah, a berhingga ----------------
    ok_k = terdefinisi_di_sisi(f, x, a, "-")
    ok_r = terdefinisi_di_sisi(f, x, a, "+")
    if not (ok_k and ok_r):
        sisi_ada = "kanan" if ok_r else ("kiri" if ok_k else None)
        teks = ("Limit dua arah mensyaratkan fungsi terdefinisi (real) di kedua sisi $x=" + _tex(a) + "$. ")
        if sisi_ada:
            s = "+" if sisi_ada == "kanan" else "-"
            nilai_ada = hitung_limit_sisi(f, x, a, s)
            teks += (f"Di sisi {'kiri' if sisi_ada == 'kanan' else 'kanan'} fungsi tidak terdefinisi, "
                     f"sehingga limit dua arah **tidak ada**. Limit sepihak dari sisi {sisi_ada} adalah "
                     f"${_tex(nilai_ada)}$.")
            peringatan.append(f"Limit dua arah tidak ada, tetapi limit {sisi_ada} = {_t(nilai_ada)}. "
                              f"Pilih arah '{sisi_ada.capitalize()}' untuk mendapatkannya.")
        else:
            teks += "Fungsi tidak terdefinisi di kedua sisi."
            peringatan.append("Fungsi tidak terdefinisi di sekitar titik tersebut.")
        ctx.tambah("Periksa domain", 0, teks)
        return dict(hasil=None, langkah=ctx.langkah, metode=["Pemeriksaan domain"], peringatan=peringatan,
                    kiri=None, kanan=None)

    kiri = hitung_limit_sisi(f, x, a, "-")
    kanan = hitung_limit_sisi(f, x, a, "+")
    if kiri is None or kanan is None:
        raise HitungError("SymPy tidak berhasil menghitung limit ini. Coba bentuk fungsi yang lebih sederhana.")
    if any(isinstance(v, sp.AccumBounds) or v.has(sp.AccumBounds) for v in (kiri, kanan)):
        ctx.tambah("Fungsi berosilasi", 0,
                   "Nilai fungsi terus berosilasi di sekitar titik (tidak mendekati satu bilangan), "
                   "sehingga limitnya tidak ada.")
        return dict(hasil=None, langkah=ctx.langkah, metode=["Analisis osilasi"],
                    peringatan=["Fungsi berosilasi di sekitar titik tersebut; limit tidak ada."],
                    kiri=None, kanan=None)
    sama = (kiri == kanan) or (_berhingga(kiri) and _berhingga(kanan) and sp.simplify(kiri - kanan) == 0)

    bentuk, _ = kenali_bentuk(f, x, a, "+")
    if bentuk == "langsung":
        ctx.dua_arah = True
        _sisi_dengan_langkah(ctx, f, a, "+", 0, kanan)
    elif sama:
        ctx.dua_arah = True
        _sisi_dengan_langkah(ctx, f, a, "+", 0, kanan)
        ctx.dua_arah = False
        ctx.tambah("Periksa limit kiri dan kanan", 0,
                   "Limit dua arah ada bila limit kiri = limit kanan.",
                   [rf"\lim_{{x\to {_tex(a)}^{{-}}}} f(x) = {_tex(kiri)},\qquad "
                    rf"\lim_{{x\to {_tex(a)}^{{+}}}} f(x) = {_tex(kanan)}"])
    else:
        ctx.tambah("Hitung limit kiri", 0)
        _sisi_dengan_langkah(ctx, f, a, "-", 1, kiri)
        ctx.tambah("Hitung limit kanan", 0)
        _sisi_dengan_langkah(ctx, f, a, "+", 1, kanan)
        ctx.tambah("Bandingkan limit kiri dan kanan", 0,
                   "Limit kiri ≠ limit kanan, sehingga limit dua arah **tidak ada**.",
                   [rf"\lim_{{x\to {_tex(a)}^{{-}}}} f(x) = {_tex(kiri)} \;\neq\; "
                    rf"{_tex(kanan)} = \lim_{{x\to {_tex(a)}^{{+}}}} f(x)"])
        peringatan.append(f"Limit kiri ({_t(kiri)}) ≠ limit kanan ({_t(kanan)}); limit dua arah tidak ada.")
        return dict(hasil=None, langkah=ctx.langkah, metode=ctx.metode, peringatan=peringatan,
                    kiri=kiri, kanan=kanan)

    if _inf(kanan):
        peringatan.append("Limit divergen ke " + ("+∞" if kanan == sp.oo else "−∞") +
                          " (tidak ada sebagai bilangan real).")
    return dict(hasil=kanan, langkah=ctx.langkah, metode=ctx.metode, peringatan=peringatan,
                kiri=kiri, kanan=kanan)
