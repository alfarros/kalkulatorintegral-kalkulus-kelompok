"""
Langkah penyelesaian INTEGRAL TAK TENTU.

Sumber langkah: sympy.integrals.manualintegrate.integral_steps, yang
mengembalikan pohon "aturan" (rule) seperti PowerRule, URule (substitusi),
PartsRule (parsial), dst. Pohon itu diterjemahkan ke penjelasan berbahasa
Indonesia. Bila SymPy tidak bisa memberi pohon langkah (mis. integral
non-elementer), dipakai penjelasan manual + hasil dari sp.integrate.
"""
from __future__ import annotations

import sympy as sp
from sympy.integrals import manualintegrate as mi

from .model import Langkah

MAKS_LANGKAH = 40


def _tex(e) -> str:
    return sp.latex(e)


def _int(integrand, var) -> str:
    return rf"\int {_tex(integrand)}\,d{_tex(var)}"


class _Penerjemah:
    """Menerjemahkan pohon rule SymPy menjadi daftar Langkah."""

    def __init__(self):
        self.langkah: list[Langkah] = []
        self.metode: list[str] = []

    def _metode(self, nama: str) -> None:
        if nama not in self.metode:
            self.metode.append(nama)

    def _tambah(self, judul, level, teks="", rumus=None) -> Langkah:
        lk = Langkah(judul=judul, teks=teks, rumus=rumus or [], level=level)
        self.langkah.append(lk)
        return lk

    # ------------------------------------------------------------------
    def terjemah(self, r, level: int = 0) -> None:
        if len(self.langkah) >= MAKS_LANGKAH:
            return
        nama = type(r).__name__
        metode = getattr(self, f"_r_{nama}", None)
        if metode is None:
            self._r_umum(r, level)
        else:
            metode(r, level)

    # ---- aturan dasar -------------------------------------------------
    def _r_ConstantRule(self, r, level):
        self._metode("Rumus dasar (integral konstanta)")
        self._tambah("Integral konstanta", level,
                     "Integral dari konstanta $c$ adalah $c\\,x$.",
                     [rf"{_int(r.integrand, r.variable)} = {_tex(r.eval())}"])

    def _r_PowerRule(self, r, level):
        self._metode("Rumus dasar (aturan pangkat)")
        n = r.exp
        if r.base == r.variable and n != -1:
            self._tambah("Aturan pangkat", level,
                         "Naikkan pangkat sebanyak 1, lalu bagi dengan pangkat yang baru.",
                         [r"\int x^{n}\,dx = \frac{x^{n+1}}{n+1} + C \quad (n \neq -1)",
                          rf"{_int(r.integrand, r.variable)} = {_tex(r.eval())}"])
        else:
            self._tambah("Integral pangkat", level, "",
                         [rf"{_int(r.integrand, r.variable)} = {_tex(r.eval())}"])

    def _r_ReciprocalRule(self, r, level):
        self._metode("Rumus dasar (integral 1/x)")
        self._tambah("Integral 1/x", level,
                     "Integral dari $1/x$ adalah logaritma natural (nilai mutlak argumen, $\\ln|x|$).",
                     [r"\int \frac{1}{x}\,dx = \ln|x| + C",
                      rf"{_int(r.integrand, r.variable)} = {_tex(r.eval())}"])

    def _r_ExpRule(self, r, level):
        self._metode("Rumus dasar (eksponensial)")
        if r.base == sp.E:
            rumus = [r"\int e^{x}\,dx = e^{x} + C"]
        else:
            rumus = [r"\int a^{x}\,dx = \frac{a^{x}}{\ln a} + C"]
        self._tambah("Integral eksponensial", level, "",
                     rumus + [rf"{_int(r.integrand, r.variable)} = {_tex(r.eval())}"])

    _TRIG = {
        "SinRule": ("sin", r"\int \sin x\,dx = -\cos x + C"),
        "CosRule": ("cos", r"\int \cos x\,dx = \sin x + C"),
        "Sec2Rule": ("sec²", r"\int \sec^{2} x\,dx = \tan x + C"),
        "Csc2Rule": ("csc²", r"\int \csc^{2} x\,dx = -\cot x + C"),
        "SecTanRule": ("sec·tan", r"\int \sec x\tan x\,dx = \sec x + C"),
        "CscCotRule": ("csc·cot", r"\int \csc x\cot x\,dx = -\csc x + C"),
        "SinhRule": ("sinh", r"\int \sinh x\,dx = \cosh x + C"),
        "CoshRule": ("cosh", r"\int \cosh x\,dx = \sinh x + C"),
        "ArctanRule": ("arctan", r"\int \frac{1}{1+x^{2}}\,dx = \arctan x + C"),
        "ArcsinRule": ("arcsin", r"\int \frac{1}{\sqrt{1-x^{2}}}\,dx = \arcsin x + C"),
        "ArcsinhRule": ("arsinh", r"\int \frac{1}{\sqrt{x^{2}+1}}\,dx = \operatorname{arsinh} x + C"),
    }

    def _rumus_dasar(self, r, level):
        nama = type(r).__name__
        label, rumus = self._TRIG[nama]
        self._metode(f"Rumus dasar ({label})")
        self._tambah(f"Rumus dasar: {label}", level, "",
                     [rumus, rf"{_int(r.integrand, r.variable)} = {_tex(r.eval())}"])

    _r_SinRule = _r_CosRule = _r_Sec2Rule = _r_Csc2Rule = _rumus_dasar
    _r_SecTanRule = _r_CscCotRule = _r_SinhRule = _r_CoshRule = _rumus_dasar
    _r_ArctanRule = _r_ArcsinRule = _r_ArcsinhRule = _rumus_dasar

    def _r_TrigRule(self, r, level):
        self._metode("Rumus dasar trigonometri")
        self._tambah("Rumus integral trigonometri", level, "",
                     [rf"{_int(r.integrand, r.variable)} = {_tex(r.eval())}"])

    # ---- struktur ------------------------------------------------------
    def _r_ConstantTimesRule(self, r, level):
        self._metode("Sifat kelipatan konstanta")
        self._tambah("Keluarkan konstanta", level,
                     "Konstanta pengali boleh dikeluarkan dari tanda integral.",
                     [rf"{_int(r.integrand, r.variable)} = {_tex(r.constant)}{_int(r.other, r.variable)}"])
        self.terjemah(r.substep, level + 1)

    def _r_AddRule(self, r, level):
        self._metode("Sifat penjumlahan (integralkan suku demi suku)")
        suku = " + ".join(_int(s.integrand, r.variable) for s in r.substeps)
        self._tambah("Integralkan suku demi suku", level,
                     "Integral dari jumlah sama dengan jumlah integral tiap suku.",
                     [rf"{_int(r.integrand, r.variable)} = {suku}"])
        for s in r.substeps:
            self.terjemah(s, level + 1)

    def _r_AlternativeRule(self, r, level):
        # Ada beberapa cara; pakai alternatif pertama yang bisa diterjemahkan.
        if r.alternatives:
            self.terjemah(r.alternatives[0], level)

    def _r_RewriteRule(self, r, level):
        self._metode("Penulisan ulang integran")
        self._tambah("Tulis ulang integran", level,
                     "Integran ditulis dalam bentuk yang setara agar lebih mudah diintegralkan.",
                     [rf"{_int(r.integrand, r.variable)} = {_int(r.rewritten, r.variable)}"])
        self.terjemah(r.substep, level + 1)

    def _r_URule(self, r, level):
        self._metode("Substitusi (u-substitution)")
        u = r.u_var
        var = r.variable
        du = sp.diff(r.u_func, var)
        self._tambah("Substitusi u", level,
                     f"Pilih $u = {_tex(r.u_func)}$, sehingga $du = \\left({_tex(du)}\\right)d{_tex(var)}$. "
                     "Integral diubah ke variabel $u$, diselesaikan, lalu $u$ dikembalikan ke $x$.",
                     [rf"u = {_tex(r.u_func)}, \qquad du = {_tex(du)}\,d{_tex(var)}",
                      rf"{_int(r.integrand, var)} = {_int(r.substep.integrand, u)}"])
        self.terjemah(r.substep, level + 1)
        self._tambah("Kembalikan u ke x", level, "",
                     [rf"u = {_tex(r.u_func)} \;\Rightarrow\; {_int(r.integrand, var)} = {_tex(r.eval())}"])

    def _r_PartsRule(self, r, level):
        self._metode("Integral parsial")
        var = r.variable
        v = r.v_step.eval() if r.v_step is not None else None
        du = sp.diff(r.u, var)
        self._tambah("Integral parsial", level,
                     f"Pilih $u = {_tex(r.u)}$ dan $dv = {_tex(r.dv)}\\,d{_tex(var)}$ "
                     "(petunjuk: pilih $u$ yang makin sederhana bila diturunkan - urutan LIATE).",
                     [r"\int u\,dv = u\,v - \int v\,du",
                      rf"u = {_tex(r.u)},\quad du = {_tex(du)}\,d{_tex(var)}",
                      rf"dv = {_tex(r.dv)}\,d{_tex(var)},\quad v = {_tex(v)}",
                      rf"{_int(r.integrand, var)} = \left({_tex(r.u)}\right)\left({_tex(v)}\right) - \int \left({_tex(v)}\right)\left({_tex(du)}\right)d{_tex(var)}"])
        if r.second_step is not None:
            self._tambah("Selesaikan integral sisanya", level + 1,
                         "", [rf"\int {_tex(r.second_step.integrand)}\,d{_tex(var)}"])
            self.terjemah(r.second_step, level + 2)
        self._tambah("Hasil integral parsial", level, "",
                     [rf"{_int(r.integrand, var)} = {_tex(r.eval())}"])

    def _r_CyclicPartsRule(self, r, level):
        self._metode("Integral parsial berulang (siklik)")
        self._tambah("Integral parsial berulang", level,
                     "Integral parsial dipakai dua kali; integral semula muncul kembali di ruas kanan, "
                     "lalu dipindahkan ke ruas kiri dan diselesaikan secara aljabar.",
                     [rf"I = {_int(r.integrand, r.variable)}",
                      rf"I = {_tex(r.eval())}"])

    def _r_DontKnowRule(self, r, level):
        raise _TidakAdaLangkah()

    # ---- cadangan -------------------------------------------------------
    def _r_umum(self, r, level):
        """Aturan yang belum punya terjemahan khusus."""
        nama = type(r).__name__.replace("Rule", "")
        self._metode(f"Aturan {nama}")
        try:
            hasil = r.eval()
            rumus = [rf"{_int(r.integrand, r.variable)} = {_tex(hasil)}"]
        except Exception:  # noqa: BLE001
            rumus = []
        self._tambah(f"Aturan {nama}", level,
                     "SymPy memakai aturan standar tabel integral untuk bentuk ini.", rumus)
        sub = getattr(r, "substep", None)
        if sub is not None:
            self.terjemah(sub, level + 1)


class _TidakAdaLangkah(Exception):
    """Pohon langkah SymPy tidak lengkap (ada DontKnowRule)."""


def _ada_dont_know(r) -> bool:
    """Telusuri pohon rule: adakah DontKnowRule?"""
    if r is None:
        return False
    if type(r).__name__ == "DontKnowRule":
        return True
    for nama in ("substep", "second_step", "v_step"):
        if _ada_dont_know(getattr(r, nama, None)):
            return True
    for nama in ("substeps", "alternatives", "parts_rules"):
        for s in getattr(r, nama, None) or []:
            if _ada_dont_know(s):
                return True
    return False


def langkah_integral_tak_tentu(f: sp.Expr, x: sp.Symbol):
    """Kembalikan (antiturunan, langkah, metode, dari_manual).

    antiturunan  : ekspresi F(x) tanpa +C (None bila tidak ada bentuk tertutup)
    dari_manual  : True bila langkah berasal dari pohon rule SymPy
    """
    langkah: list[Langkah] = [Langkah("Tuliskan soal", rumus=[rf"\int {_tex(f)}\,dx"])]

    # 1) Coba pohon langkah eksplisit dari SymPy
    try:
        aturan = mi.integral_steps(f, x)
        if _ada_dont_know(aturan):
            raise _TidakAdaLangkah()
        penerjemah = _Penerjemah()
        penerjemah.terjemah(aturan)
        F = aturan.eval()
        if F is None or F.has(sp.Integral):
            raise _TidakAdaLangkah()
        # Pengaman: turunan F harus kembali ke integran
        if sp.simplify(sp.diff(F, x) - f) != 0:
            raise _TidakAdaLangkah()
        langkah.append(Langkah(
            "Identifikasi metode",
            teks="Metode integrasi yang dipakai:\n\n" + "\n".join(f"- {m}" for m in penerjemah.metode),
        ))
        langkah.append(Langkah("Terapkan metode langkah demi langkah"))
        langkah.extend(penerjemah.langkah)
        F_sederhana = F
        langkah.append(Langkah(
            "Hasil + konstanta integrasi",
            teks="Karena integral tak tentu mewakili seluruh keluarga antiturunan, tambahkan konstanta $C$.",
            rumus=[rf"\int {_tex(f)}\,dx = {_tex(F_sederhana)} + C"],
        ))
        langkah.append(Langkah(
            "Verifikasi dengan turunan",
            teks="Turunkan hasilnya; harus kembali ke integran.",
            rumus=[rf"\frac{{d}}{{dx}}\left[{_tex(F_sederhana)}\right] = {_tex(sp.simplify(sp.diff(F_sederhana, x)))}"],
        ))
        return F_sederhana, langkah, penerjemah.metode, True
    except _TidakAdaLangkah:
        pass
    except Exception:  # noqa: BLE001 - manualintegrate bisa gagal pada bentuk aneh
        pass

    # 2) Cadangan: sp.integrate + penjelasan manual
    F = sp.integrate(f, x)
    if F.has(sp.Integral):
        langkah.append(Langkah(
            "Periksa bentuk tertutup",
            teks="SymPy tidak menemukan antiturunan dalam bentuk fungsi elementer/khusus yang dikenalnya. "
                 "Integral ini kemungkinan tidak memiliki bentuk tertutup (contoh klasik: $\\int e^{x^2}dx$ "
                 "tanpa fungsi galat). Integral tentu tetap bisa dihampiri secara numerik.",
        ))
        return None, langkah, [], False

    langkah.append(Langkah(
        "Identifikasi metode",
        teks="Langkah rinci tidak tersedia dari SymPy untuk bentuk ini. Penjelasan umum: integran diselesaikan "
             "dengan kombinasi metode standar (rumus dasar, substitusi, integral parsial, pecahan parsial, "
             "atau substitusi trigonometri). SymPy memilih metode otomatis (algoritma Risch/heuristik).",
    ))
    langkah.append(Langkah(
        "Hasil + konstanta integrasi",
        rumus=[rf"\int {_tex(f)}\,dx = {_tex(F)} + C"],
    ))
    langkah.append(Langkah(
        "Verifikasi dengan turunan",
        teks="Turunkan hasilnya; harus kembali ke integran.",
        rumus=[rf"\frac{{d}}{{dx}}\left[{_tex(F)}\right] = {_tex(sp.simplify(sp.diff(F, x)))}"],
    ))
    return F, langkah, ["Metode otomatis SymPy"], False
