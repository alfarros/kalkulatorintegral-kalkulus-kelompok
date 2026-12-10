"""
Langkah penyelesaian TURUNAN.

Pendekatan: fungsi dibedah secara rekursif menurut struktur pohon ekspresinya
(jumlah, kelipatan konstanta, perkalian, pembagian, pangkat, fungsi komposisi).
Setiap simpul menghasilkan satu langkah berisi aturan yang dipakai + penerapannya.
Nilai tiap potongan dihitung dengan sp.diff sehingga langkah selalu konsisten
dengan hasil akhir.
"""
from __future__ import annotations

import sympy as sp

from .model import Langkah

_U = sp.Symbol("u")  # variabel bantu untuk menuliskan rumus turunan fungsi dasar

# Nama aturan untuk fungsi dasar
_NAMA_FUNGSI = {
    sp.sin: "sinus", sp.cos: "kosinus", sp.tan: "tangen", sp.cot: "kotangen",
    sp.sec: "sekan", sp.csc: "kosekan", sp.exp: "eksponensial e^u", sp.log: "logaritma natural",
    sp.asin: "arcsin", sp.acos: "arccos", sp.atan: "arctan", sp.acot: "arccot",
    sp.sinh: "sinus hiperbolik", sp.cosh: "kosinus hiperbolik", sp.tanh: "tangen hiperbolik",
    sp.coth: "kotangen hiperbolik", sp.Abs: "nilai mutlak",
    sp.asinh: "arcsinh", sp.acosh: "arccosh", sp.atanh: "arctanh",
}

MAKS_LANGKAH = 40  # batas jumlah langkah agar tampilan tetap terbaca


def _tex(e) -> str:
    return sp.latex(e)


def _d_dx(e) -> str:
    """LaTeX untuk d/dx (e)."""
    return rf"\frac{{d}}{{dx}}\left({_tex(e)}\right)"


class _Penurun:
    """Membangun daftar langkah turunan secara rekursif."""

    def __init__(self, x: sp.Symbol):
        self.x = x
        self.langkah: list[Langkah] = []
        self.aturan: list[str] = []      # urutan aturan unik yang dipakai

    # -- utilitas -----------------------------------------------------------
    def _catat_aturan(self, nama: str) -> None:
        if nama not in self.aturan:
            self.aturan.append(nama)

    def _baru(self, judul: str, level: int) -> Langkah:
        """Sisipkan langkah kosong (diisi setelah anak-anaknya selesai dihitung)."""
        lk = Langkah(judul=judul, level=level)
        self.langkah.append(lk)
        return lk

    # -- inti rekursi -------------------------------------------------------
    def turunan(self, f: sp.Expr, level: int = 0) -> sp.Expr:
        """Kembalikan df/dx dan tambahkan langkah-langkahnya."""
        x = self.x

        # Terlalu banyak langkah -> hitung langsung tanpa rincian.
        if len(self.langkah) >= MAKS_LANGKAH:
            return sp.diff(f, x)

        # 1) Konstanta
        if not f.has(x):
            self._catat_aturan("Aturan konstanta")
            lk = self._baru("Aturan konstanta", level)
            lk.teks = "Turunan dari suatu konstanta selalu nol."
            lk.rumus = [rf"{_d_dx(f)} = 0"]
            return sp.Integer(0)

        # 2) Variabel x itu sendiri
        if f == x:
            self._catat_aturan("Turunan x")
            lk = self._baru("Turunan x", level)
            lk.rumus = [r"\frac{d}{dx}(x) = 1"]
            return sp.Integer(1)

        # 3) Penjumlahan / pengurangan
        if f.is_Add:
            return self._jumlah(f, level)

        # 4) Perkalian / pembagian
        if f.is_Mul:
            return self._kali(f, level)

        # 5) Pangkat
        if f.is_Pow:
            return self._pangkat(f, level)

        # 6) Fungsi dasar (sin, cos, exp, ln, ...) dengan aturan rantai
        if isinstance(f, sp.Function) and len(f.args) == 1:
            return self._fungsi(f, level)

        # 7) Lainnya: serahkan ke SymPy
        hasil = sp.diff(f, x)
        self._catat_aturan("Dihitung SymPy")
        lk = self._baru("Turunan langsung (SymPy)", level)
        lk.teks = "Bentuk ini tidak dipecah lebih lanjut; turunannya dihitung langsung oleh SymPy."
        lk.rumus = [rf"{_d_dx(f)} = {_tex(hasil)}"]
        return hasil

    # -- aturan jumlah ------------------------------------------------------
    def _jumlah(self, f: sp.Expr, level: int) -> sp.Expr:
        self._catat_aturan("Aturan jumlah/selisih")
        lk = self._baru("Aturan jumlah/selisih", level)
        suku = list(f.args)
        lk.teks = ("Turunan dari jumlah (atau selisih) fungsi sama dengan jumlah (atau selisih) "
                   "turunan tiap sukunya. Turunkan suku demi suku.")
        lk.rumus = [
            r"\frac{d}{dx}\left[u + v\right] = \frac{d}{dx}(u) + \frac{d}{dx}(v)",
            rf"{_d_dx(f)} = " + " + ".join(_d_dx(s) for s in suku),
        ]
        hasil = [self.turunan(s, level + 1) for s in suku]
        total = sp.Add(*hasil)
        lk.rumus.append(rf"{_d_dx(f)} = {_tex(total)}")
        return total

    # -- perkalian & pembagian ---------------------------------------------
    def _kali(self, f: sp.Expr, level: int) -> sp.Expr:
        x = self.x
        # (a) kelipatan konstanta: c * g(x)
        c, g = f.as_independent(x, as_Add=False)
        if c != 1:
            self._catat_aturan("Aturan kelipatan konstanta")
            lk = self._baru("Aturan kelipatan konstanta", level)
            lk.teks = "Konstanta pengali boleh dikeluarkan dari turunan."
            lk.rumus = [
                r"\frac{d}{dx}\left[c\cdot g(x)\right] = c\cdot \frac{d}{dx}\left[g(x)\right]",
                rf"{_d_dx(f)} = {_tex(c)}\cdot {_d_dx(g)}",
            ]
            dg = self.turunan(g, level + 1)
            hasil = c * dg
            lk.rumus.append(rf"{_d_dx(f)} = {_tex(c)}\cdot\left({_tex(dg)}\right) = {_tex(hasil)}")
            return hasil

        # (b) pembagian: ada faktor berpangkat negatif yang memuat x
        pembilang, penyebut = sp.fraction(f)
        if penyebut != 1 and penyebut.has(x):
            return self._bagi(f, pembilang, penyebut, level)

        # (c) perkalian biasa: u * v  (jika >2 faktor, v = hasil kali sisanya)
        faktor = list(sp.Mul.make_args(f))
        u = faktor[0]
        v = sp.Mul(*faktor[1:])
        self._catat_aturan("Aturan perkalian")
        lk = self._baru("Aturan perkalian", level)
        lk.teks = (f"Fungsi berbentuk hasil kali $u\\cdot v$ dengan $u = {_tex(u)}$ dan $v = {_tex(v)}$. "
                   "Turunkan $u$ dan $v$ secara terpisah, lalu gabungkan dengan aturan perkalian.")
        lk.rumus = [r"\frac{d}{dx}\left[u\cdot v\right] = u'\,v + u\,v'"]
        sub1 = self._baru("Turunan u", level + 1)
        sub1.rumus = [rf"u = {_tex(u)}"]
        du = self.turunan(u, level + 2)
        sub2 = self._baru("Turunan v", level + 1)
        sub2.rumus = [rf"v = {_tex(v)}"]
        dv = self.turunan(v, level + 2)
        hasil = du * v + u * dv
        lk.rumus += [
            rf"u' = {_tex(du)},\qquad v' = {_tex(dv)}",
            rf"{_d_dx(f)} = \left({_tex(du)}\right)\left({_tex(v)}\right) + \left({_tex(u)}\right)\left({_tex(dv)}\right)",
            rf"{_d_dx(f)} = {_tex(hasil)}",
        ]
        return hasil

    def _bagi(self, f, u: sp.Expr, v: sp.Expr, level: int) -> sp.Expr:
        self._catat_aturan("Aturan hasil bagi")
        lk = self._baru("Aturan hasil bagi", level)
        lk.teks = (f"Fungsi berbentuk hasil bagi $\\dfrac{{u}}{{v}}$ dengan pembilang $u = {_tex(u)}$ "
                   f"dan penyebut $v = {_tex(v)}$.")
        lk.rumus = [r"\frac{d}{dx}\left[\frac{u}{v}\right] = \frac{u'\,v - u\,v'}{v^{2}}"]
        sub1 = self._baru("Turunan u (pembilang)", level + 1)
        sub1.rumus = [rf"u = {_tex(u)}"]
        du = self.turunan(u, level + 2)
        sub2 = self._baru("Turunan v (penyebut)", level + 1)
        sub2.rumus = [rf"v = {_tex(v)}"]
        dv = self.turunan(v, level + 2)
        hasil = (du * v - u * dv) / v**2
        lk.rumus += [
            rf"u' = {_tex(du)},\qquad v' = {_tex(dv)}",
            rf"{_d_dx(f)} = \frac{{\left({_tex(du)}\right)\left({_tex(v)}\right) - \left({_tex(u)}\right)\left({_tex(dv)}\right)}}"
            rf"{{\left({_tex(v)}\right)^{{2}}}}",
            rf"{_d_dx(f)} = {_tex(hasil)}",
        ]
        return hasil

    # -- pangkat ------------------------------------------------------------
    def _pangkat(self, f: sp.Expr, level: int) -> sp.Expr:
        x = self.x
        b, e = f.as_base_exp()

        # x^n atau u^n (pangkat konstan)
        if not e.has(x):
            if b == x:
                self._catat_aturan("Aturan pangkat")
                lk = self._baru("Aturan pangkat", level)
                hasil = e * x ** (e - 1)
                lk.teks = "Pangkat turun menjadi pengali, lalu pangkatnya dikurangi 1."
                lk.rumus = [
                    r"\frac{d}{dx}\left[x^{n}\right] = n\,x^{\,n-1}",
                    rf"{_d_dx(f)} = {_tex(e)}\,x^{{{_tex(e)}-1}} = {_tex(hasil)}",
                ]
                return hasil
            self._catat_aturan("Aturan rantai + aturan pangkat")
            lk = self._baru("Aturan rantai + aturan pangkat", level)
            lk.teks = (f"Bagian dalam $u = {_tex(b)}$ bukan sekadar $x$, sehingga dipakai aturan rantai "
                       "bersama aturan pangkat.")
            lk.rumus = [r"\frac{d}{dx}\left[u^{n}\right] = n\,u^{\,n-1}\cdot u'"]
            sub = self._baru("Turunan fungsi dalam u", level + 1)
            sub.rumus = [rf"u = {_tex(b)}"]
            du = self.turunan(b, level + 2)
            hasil = e * b ** (e - 1) * du
            lk.rumus += [
                rf"u' = {_tex(du)}",
                rf"{_d_dx(f)} = {_tex(e)}\left({_tex(b)}\right)^{{{_tex(e - 1)}}}\cdot\left({_tex(du)}\right)",
                rf"{_d_dx(f)} = {_tex(hasil)}",
            ]
            return hasil

        # a^u dengan a konstan, a != e  (e^u otomatis menjadi exp(u) di SymPy)
        if not b.has(x):
            self._catat_aturan("Aturan eksponensial a^u")
            lk = self._baru("Aturan eksponensial a^u", level)
            lk.teks = f"Basis $a = {_tex(b)}$ konstan, pangkatnya $u = {_tex(e)}$ bergantung pada $x$."
            lk.rumus = [r"\frac{d}{dx}\left[a^{u}\right] = a^{u}\,\ln(a)\cdot u'"]
            if e == x:
                du = sp.Integer(1)
            else:
                sub = self._baru("Turunan pangkat u", level + 1)
                sub.rumus = [rf"u = {_tex(e)}"]
                du = self.turunan(e, level + 2)
            hasil = f * sp.log(b) * du
            lk.rumus += [
                rf"u' = {_tex(du)}",
                rf"{_d_dx(f)} = {_tex(f)}\cdot\ln\left({_tex(b)}\right)\cdot\left({_tex(du)}\right) = {_tex(hasil)}",
            ]
            return hasil

        # u(x)^v(x): turunan logaritmik
        self._catat_aturan("Turunan logaritmik")
        lk = self._baru("Turunan logaritmik", level)
        lk.teks = ("Basis dan pangkat sama-sama memuat $x$. Tulis $y = u^{v}$, ambil $\\ln$ kedua ruas, "
                   "lalu turunkan secara implisit.")
        lk.rumus = [
            r"y = u^{v} \;\Rightarrow\; \ln y = v\ln u",
            r"\frac{y'}{y} = v'\ln u + v\,\frac{u'}{u} \;\Rightarrow\; y' = u^{v}\left(v'\ln u + \frac{v\,u'}{u}\right)",
        ]
        du = sp.diff(b, x)
        dv = sp.diff(e, x)
        hasil = f * (dv * sp.log(b) + e * du / b)
        lk.rumus += [
            rf"u = {_tex(b)},\; v = {_tex(e)},\; u' = {_tex(du)},\; v' = {_tex(dv)}",
            rf"{_d_dx(f)} = {_tex(hasil)}",
        ]
        return hasil

    # -- fungsi dasar + aturan rantai ----------------------------------------
    def _fungsi(self, f: sp.Expr, level: int) -> sp.Expr:
        x = self.x
        u = f.args[0]
        nama = _NAMA_FUNGSI.get(f.func, f.func.__name__)
        luar = sp.diff(f.func(_U), _U)             # turunan fungsi luar terhadap u
        rumus_dasar = rf"\frac{{d}}{{du}}\left[{_tex(f.func(_U))}\right] = {_tex(luar)}"

        if u == x:
            self._catat_aturan(f"Turunan fungsi {nama}")
            lk = self._baru(f"Turunan fungsi {nama}", level)
            hasil = luar.subs(_U, x)
            lk.rumus = [rf"{_d_dx(f)} = {_tex(hasil)}"]
            return hasil

        self._catat_aturan("Aturan rantai")
        lk = self._baru(f"Aturan rantai pada fungsi {nama}", level)
        lk.teks = (f"Fungsi luarnya adalah {nama}, fungsi dalamnya $u = {_tex(u)}$. "
                   "Turunkan fungsi luar (dengan $u$ dibiarkan), lalu kalikan dengan turunan $u$.")
        lk.rumus = [rumus_dasar, r"\frac{d}{dx}\left[g(u)\right] = g'(u)\cdot u'"]
        sub = self._baru("Turunan fungsi dalam u", level + 1)
        sub.rumus = [rf"u = {_tex(u)}"]
        du = self.turunan(u, level + 2)
        hasil = luar.subs(_U, u) * du
        lk.rumus += [
            rf"u' = {_tex(du)}",
            rf"{_d_dx(f)} = \left({_tex(luar.subs(_U, u))}\right)\cdot\left({_tex(du)}\right) = {_tex(hasil)}",
        ]
        return hasil


# --------------------------------------------------------------------------
# API publik
# --------------------------------------------------------------------------
def _bentuk_turunan_ke(n: int) -> str:
    """Notasi LaTeX untuk turunan ke-n."""
    return {1: "f'(x)", 2: "f''(x)", 3: "f'''(x)"}.get(n, rf"f^{{({n})}}(x)")


def buat_langkah_turunan(f: sp.Expr, x: sp.Symbol, n: int, hasil_akhir: sp.Expr):
    """Susun langkah turunan ke-n dari f.

    Mengembalikan (langkah, daftar_aturan). `hasil_akhir` adalah hasil resmi
    (sudah disederhanakan) yang dipakai sebagai kebenaran dasar.
    """
    langkah: list[Langkah] = []
    aturan_semua: list[str] = []

    # Langkah 1: soal
    if n == 1:
        soal = rf"f(x) = {_tex(f)}\quad\Longrightarrow\quad \text{{cari }} f'(x) = \frac{{d}}{{dx}}\left[{_tex(f)}\right]"
    else:
        soal = rf"f(x) = {_tex(f)}\quad\Longrightarrow\quad \text{{cari }} f^{{({n})}}(x) = \frac{{d^{{{n}}}}}{{dx^{{{n}}}}}\left[{_tex(f)}\right]"
    langkah.append(Langkah("Tuliskan soal", rumus=[soal]))

    # Turunan pertama: rinci
    p = _Penurun(x)
    mentah = p.turunan(f)
    tempat_aturan = len(langkah)  # indeks sisip "Identifikasi aturan"
    langkah.append(Langkah(
        "Identifikasi aturan",
        teks="Aturan turunan yang dibutuhkan untuk fungsi ini:\n\n"
             + "\n".join(f"- {a}" for a in p.aturan),
    ))
    langkah.append(Langkah(
        "Terapkan aturan satu per satu" if n == 1 else "Terapkan aturan satu per satu (turunan pertama)",
        teks="Fungsi dibedah dari bentuk terluar ke bagian dalam.",
    ))
    langkah.extend(p.langkah)
    aturan_semua.extend(p.aturan)

    d1 = sp.diff(f, x)
    d1_sederhana = sp.simplify(d1)
    if n == 1:
        if sp.simplify(mentah - d1) == 0:
            rumus = [rf"f'(x) = {_tex(mentah)}"]
            if _tex(mentah) != _tex(d1_sederhana):
                rumus.append(rf"f'(x) = {_tex(d1_sederhana)}")
            langkah.append(Langkah("Sederhanakan", teks="Gabungkan dan sederhanakan hasil penerapan aturan.", rumus=rumus))
        else:  # pengaman: seharusnya tidak terjadi
            langkah.append(Langkah("Hasil", rumus=[rf"f'(x) = {_tex(hasil_akhir)}"]))
        return langkah, aturan_semua

    # Turunan ke-2 .. ke-n: tampilkan ringkas, satu langkah per tingkat
    langkah.append(Langkah("Turunan pertama", rumus=[rf"f'(x) = {_tex(d1_sederhana)}"]))
    sebelumnya = d1_sederhana
    for k in range(2, n + 1):
        pk = _Penurun(x)
        pk.turunan(sebelumnya)
        for a in pk.aturan:
            if a not in aturan_semua:
                aturan_semua.append(a)
        sekarang = sp.simplify(sp.diff(sebelumnya, x))
        langkah.append(Langkah(
            f"Turunan ke-{k}",
            teks="Turunkan lagi hasil sebelumnya. Aturan yang dipakai: " + ", ".join(pk.aturan) + ".",
            rumus=[rf"{_bentuk_turunan_ke(k)} = \frac{{d}}{{dx}}\left[{_tex(sebelumnya)}\right] = {_tex(sekarang)}"],
        ))
        sebelumnya = sekarang
    # sisipkan ulang daftar aturan lengkap
    langkah[tempat_aturan] = Langkah(
        "Identifikasi aturan",
        teks="Aturan turunan yang dibutuhkan:\n\n" + "\n".join(f"- {a}" for a in aturan_semua),
    )
    return langkah, aturan_semua
