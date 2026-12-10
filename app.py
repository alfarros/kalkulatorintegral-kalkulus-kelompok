"""
Kalkulator Kalkulus - antarmuka Streamlit.

File ini hanya mengurus tampilan. Semua perhitungan ada di paket `core`.
Jalankan dengan:  streamlit run app.py
"""
from __future__ import annotations

import sympy as sp
import streamlit as st

from core import calculus
from core.model import Hasil, KalkulusError
from core.parser import CONTOH_FUNGSI, parse_fungsi, parse_konstanta
from core.plotting import buat_grafik

st.set_page_config(page_title="Kalkulator Kalkulus", page_icon="∫", layout="wide")

OPERASI = ["Turunan", "Integral tak tentu", "Integral tentu", "Limit", "Evaluasi f(x)", "Grafik"]
ARAH = {"Dua arah (x → a)": "dua", "Kiri (x → a⁻)": "kiri", "Kanan (x → a⁺)": "kanan"}

# --------------------------------------------------------------------------
# Gaya ringan agar tampilan langkah mudah dibaca
# --------------------------------------------------------------------------
st.markdown(
    """
    <style>
      .block-container {padding-top: 2rem; max-width: 1200px;}
      div[data-testid="stForm"] {border-radius: 12px;}
      .kk-judul-langkah {font-weight: 600; margin-bottom: .1rem;}
      .kk-sub {color: #6b7280; font-size: .92rem; margin: 0 0 .1rem 0;}
    </style>
    """,
    unsafe_allow_html=True,
)


# --------------------------------------------------------------------------
# State awal
# --------------------------------------------------------------------------
def _init_state() -> None:
    st.session_state.setdefault("fungsi", "x^2 + sin(x)")
    st.session_state.setdefault("hasil", None)         # objek Hasil terakhir
    st.session_state.setdefault("galat", None)         # pesan galat terakhir
    st.session_state.setdefault("grafik_min", -10.0)
    st.session_state.setdefault("grafik_max", 10.0)


def _isi_contoh(teks: str) -> None:
    st.session_state["fungsi"] = teks


_init_state()


# --------------------------------------------------------------------------
# Sidebar: panduan
# --------------------------------------------------------------------------
with st.sidebar:
    st.header("Panduan input")
    st.markdown(
        """
**Penulisan fungsi** (variabel hanya `x`)

| Ditulis | Artinya |
|---|---|
| `x^2` atau `x**2` | x kuadrat |
| `2*x`, `2x` | perkalian |
| `sqrt(x)` | akar kuadrat |
| `e^x`, `exp(x)` | eksponensial |
| `ln(x)`, `log(x)` | logaritma natural |
| `log10(x)`, `log2(x)` | logaritma basis 10 / 2 |
| `sin(x)`, `cos(x)`, `tan(x)` | trigonometri |
| `asin(x)`, `atan(x)` | invers trigonometri |
| `abs(x)` | nilai mutlak |
| `pi`, `e` | konstanta π dan e |

**Batas / titik**: angka, `pi/2`, `sqrt(2)`, dan `oo` (atau `-oo`) untuk tak hingga.
        """
    )
    st.caption("Tip: tulis tanda `*` antara variabel dan fungsi, mis. `x*sin(x)` (bukan `xsin(x)`).")
    st.divider()
    st.caption("Dibuat dengan Python · SymPy · Streamlit · Plotly")


# --------------------------------------------------------------------------
# Header & input
# --------------------------------------------------------------------------
st.title("∫ Kalkulator Kalkulus")
st.caption("Turunan, integral, limit, evaluasi, dan grafik — lengkap dengan langkah penyelesaian.")

operasi = st.radio("Pilih operasi", OPERASI, horizontal=True, key="operasi")

st.write("Contoh fungsi (klik untuk mengisi):")
PER_BARIS = 4
for awal in range(0, len(CONTOH_FUNGSI), PER_BARIS):
    kolom_contoh = st.columns(PER_BARIS)
    for kol, contoh in zip(kolom_contoh, CONTOH_FUNGSI[awal:awal + PER_BARIS]):
        kol.button(contoh, key=f"contoh_{contoh}", on_click=_isi_contoh, args=(contoh,), width="stretch")

with st.form("form_input"):
    fungsi_teks = st.text_input("Fungsi f(x)", key="fungsi", placeholder="mis. x^2 + sin(x)")

    param: dict = {}
    if operasi == "Turunan":
        param["n"] = st.number_input("Orde turunan (n)", min_value=1, max_value=calculus.MAKS_ORDE,
                                     value=1, step=1)
    elif operasi == "Integral tentu":
        c1, c2 = st.columns(2)
        param["bawah"] = c1.text_input("Batas bawah", value="0", help="Angka, pi/2, sqrt(2), atau -oo")
        param["atas"] = c2.text_input("Batas atas", value="1", help="Angka, pi/2, sqrt(2), atau oo")
    elif operasi == "Limit":
        c1, c2 = st.columns(2)
        param["titik"] = c1.text_input("Limit untuk x → a, dengan a =", value="0",
                                       help="Angka, pi, atau oo / -oo untuk tak hingga")
        param["arah"] = c2.selectbox("Arah pendekatan", list(ARAH), index=0,
                                     help="Diabaikan bila a = ±∞")
    elif operasi == "Evaluasi f(x)":
        param["x0"] = st.text_input("Hitung f(x) di x =", value="1", help="Angka, pi/3, sqrt(2), dst.")
    elif operasi == "Grafik":
        c1, c2 = st.columns(2)
        param["xmin"] = c1.number_input("x minimum", value=-10.0, step=1.0)
        param["xmax"] = c2.number_input("x maksimum", value=10.0, step=1.0)

    kirim = st.form_submit_button("Hitung", type="primary", width="stretch")


# --------------------------------------------------------------------------
# Proses hitung (hanya saat tombol ditekan)
# --------------------------------------------------------------------------
def _atur_rentang(titik_penting: list[float], lebar_minimal: float = 6.0) -> None:
    """Pilih rentang grafik awal yang memuat semua titik penting."""
    if not titik_penting:
        st.session_state["grafik_min"], st.session_state["grafik_max"] = -10.0, 10.0
        return
    lo, hi = min(titik_penting), max(titik_penting)
    pusat = (lo + hi) / 2
    setengah = max((hi - lo) / 2 * 1.6, lebar_minimal / 2)
    st.session_state["grafik_min"] = round(pusat - setengah, 3)
    st.session_state["grafik_max"] = round(pusat + setengah, 3)


def _float_aman(v) -> float | None:
    try:
        if v in (sp.oo, -sp.oo):
            return None
        return float(v)
    except (TypeError, ValueError):
        return None


def proses() -> Hasil:
    """Parse input lalu panggil fungsi core yang sesuai. Lempar KalkulusError bila gagal."""
    f = parse_fungsi(fungsi_teks)

    if operasi == "Turunan":
        h = calculus.hitung_turunan(f, int(param["n"]))
        _atur_rentang([])
    elif operasi == "Integral tak tentu":
        h = calculus.hitung_integral_tak_tentu(f)
        _atur_rentang([])
    elif operasi == "Integral tentu":
        a = parse_konstanta(param["bawah"], "Batas bawah")
        b = parse_konstanta(param["atas"], "Batas atas")
        h = calculus.hitung_integral_tentu(f, a, b)
        fa, fb = _float_aman(a), _float_aman(b)
        _atur_rentang([v for v in (fa, fb) if v is not None] or [0.0],
                      lebar_minimal=6.0 if (fa is None or fb is None) else 4.0)
    elif operasi == "Limit":
        a = parse_konstanta(param["titik"], "Titik limit")
        h = calculus.hitung_limit(f, a, ARAH[param["arah"]])
        fa = _float_aman(a)
        _atur_rentang([fa] if fa is not None else [])
    elif operasi == "Evaluasi f(x)":
        x0 = parse_konstanta(param["x0"], "Titik evaluasi")
        h = calculus.evaluasi_fungsi(f, x0)
        fx = _float_aman(x0)
        _atur_rentang([fx] if fx is not None else [])
    else:  # Grafik
        xmin, xmax = float(param["xmin"]), float(param["xmax"])
        if xmin >= xmax:
            raise KalkulusError("Rentang grafik tidak valid: x minimum harus lebih kecil dari x maksimum.")
        h = Hasil("Grafik", f, None, rf"f(x) = {sp.latex(f)}", [], [], [])
        st.session_state["grafik_min"], st.session_state["grafik_max"] = xmin, xmax
    return h


if kirim:
    try:
        with st.spinner("Menghitung..."):
            st.session_state["hasil"] = proses()
            st.session_state["galat"] = None
    except KalkulusError as exc:
        st.session_state["hasil"] = None
        st.session_state["galat"] = str(exc)
    except Exception:  # noqa: BLE001 - jaring pengaman: aplikasi tidak boleh menampilkan traceback
        st.session_state["hasil"] = None
        st.session_state["galat"] = "Terjadi kesalahan tak terduga. Periksa input lalu coba lagi."

if st.session_state["galat"]:
    st.error(st.session_state["galat"])


# --------------------------------------------------------------------------
# Tampilan hasil
# --------------------------------------------------------------------------
def tampilkan_langkah(langkah: list) -> None:
    """Tampilkan daftar Langkah: judul + penjelasan + rumus LaTeX."""
    if not langkah:
        st.info("Tidak ada langkah untuk operasi ini.")
        return
    nomor = 0
    for lk in langkah:
        if lk.level == 0:
            nomor += 1
            judul = f"**{nomor}. {lk.judul}**"
        else:
            judul = f"→ _{lk.judul}_"
        if lk.level == 0:
            wadah = st.container(border=True)
        else:
            _, wadah = st.columns([min(lk.level, 4), 24 - min(lk.level, 4)])
            wadah = wadah.container(border=True)
        with wadah:
            st.markdown(judul)
            if lk.teks:
                st.markdown(lk.teks)
            for rumus in lk.rumus:
                st.latex(rumus)


def tampilkan_grafik(h: Hasil) -> None:
    c1, c2, c3 = st.columns([1, 1, 2])
    xmin = c1.number_input("x minimum", key="grafik_min", step=1.0, format="%.3f")
    xmax = c2.number_input("x maksimum", key="grafik_max", step=1.0, format="%.3f")
    c3.caption("Geser/zoom langsung pada grafik. Bagian di luar domain atau asimtot digambar terputus.")

    lapisan: dict = {}
    if h.operasi == "Turunan":
        lapisan["turunan"] = h.info["turunan"]
    elif h.operasi == "Integral tak tentu" and h.info.get("antiturunan") is not None:
        lapisan["antiturunan"] = h.info["antiturunan"]
    elif h.operasi == "Integral tentu":
        lapisan["area"] = (h.info["a"], h.info["b"])
    elif h.operasi == "Limit" and h.info.get("a") not in (sp.oo, -sp.oo):
        lapisan["garis_vertikal"] = float(h.info["a"])
        if h.hasil is not None and h.hasil.is_finite and h.hasil.is_number:
            lapisan["titik"] = (float(h.info["a"]), float(h.hasil), f"L = {sp.N(h.hasil, 5)}")
    elif h.operasi == "Evaluasi":
        y0 = h.info["y0"]
        if y0.is_number and y0.is_extended_real:
            lapisan["titik"] = (float(h.info["x0"]), float(y0), f"f({h.info['x0']}) = {sp.N(y0, 5)}")

    try:
        fig = buat_grafik(h.fungsi, float(xmin), float(xmax), **lapisan)
        st.plotly_chart(fig, width="stretch")
    except KalkulusError as exc:
        st.error(str(exc))
    except Exception:  # noqa: BLE001
        st.error("Grafik tidak dapat dibuat untuk fungsi / rentang ini.")

    keterangan = {
        "Turunan": "Garis biru = f(x); garis oranye putus-putus = turunannya.",
        "Integral tak tentu": "Garis biru = f(x); garis hijau titik-titik = satu antiturunan F(x) (dengan C = 0).",
        "Integral tentu": "Daerah berwarna menunjukkan luas bertanda di antara kurva dan sumbu-x pada [a, b].",
        "Limit": "Garis vertikal abu-abu menandai x = a; titik merah menandai nilai limit (bila berhingga).",
        "Evaluasi": "Titik merah menandai (x₀, f(x₀)).",
    }.get(h.operasi)
    if keterangan:
        st.caption(keterangan)


hasil: Hasil | None = st.session_state["hasil"]
if hasil is not None:
    st.divider()
    if hasil.operasi == "Grafik":
        st.subheader("Grafik fungsi")
        st.latex(hasil.persamaan_latex)
        tampilkan_grafik(hasil)
    else:
        tab_hasil, tab_langkah, tab_grafik = st.tabs(["Hasil", "Langkah penyelesaian", "Grafik"])

        with tab_hasil:
            st.markdown(f"##### {hasil.operasi}")
            st.latex(hasil.persamaan_latex)
            if hasil.numerik is not None:
                st.caption(f"Nilai pendekatan: {hasil.numerik}")
            for p in hasil.peringatan:
                st.warning(p)
            if hasil.metode:
                st.markdown("**Aturan / metode yang dipakai:** " + " · ".join(hasil.metode))

        with tab_langkah:
            tampilkan_langkah(hasil.langkah)

        with tab_grafik:
            tampilkan_grafik(hasil)
else:
    if not st.session_state["galat"]:
        st.info("Masukkan fungsi, pilih operasi, lalu tekan **Hitung**.")
