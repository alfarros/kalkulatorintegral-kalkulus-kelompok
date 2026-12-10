"""
Pembuatan grafik dengan Plotly (stabil & interaktif di Streamlit).

Hal yang ditangani:
  * titik di luar domain (log negatif, akar negatif) -> garis terputus, bukan galat
  * asimtot vertikal (1/x, tan x) -> garis tidak "menyambung" lewat asimtot
  * fungsi konstan, fungsi khusus (erf, Si, ...) lewat cadangan mpmath
"""
from __future__ import annotations

import warnings

import numpy as np
import plotly.graph_objects as go
import sympy as sp

from .model import X, InputError

JUMLAH_TITIK = 1600
WARNA = {"f": "#1f6feb", "turunan": "#d9480f", "antiturunan": "#2b8a3e", "area": "rgba(31,111,235,0.35)"}


def _hitung_y(ekspresi: sp.Expr, xs: np.ndarray) -> np.ndarray:
    """Nilai ekspresi pada array xs; NaN untuk titik tak terdefinisi / tidak real."""
    try:
        fn = sp.lambdify(X, ekspresi, modules=["numpy"])
        with np.errstate(all="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            y = np.asarray(fn(xs), dtype=complex)
        if y.ndim == 0:
            y = np.full(xs.shape, y)
    except Exception:  # noqa: BLE001 - fungsi khusus tanpa padanan numpy -> mpmath
        fn = sp.lambdify(X, ekspresi, modules=["mpmath"])
        y = np.full(xs.shape, np.nan, dtype=complex)
        for i, v in enumerate(xs):
            try:
                y[i] = complex(fn(float(v)))
            except Exception:  # noqa: BLE001
                y[i] = np.nan
    # Hanya nilai real yang digambar
    imag_kecil = np.abs(y.imag) <= 1e-9 * np.maximum(1.0, np.abs(y.real))
    hasil = np.where(imag_kecil, y.real, np.nan).astype(float)
    hasil[~np.isfinite(hasil)] = np.nan
    return hasil


def _potong_asimtot(xs: np.ndarray, ys: np.ndarray, batas_y: tuple) -> np.ndarray:
    """Putuskan garis di asimtot dan buang nilai yang jauh di luar jendela tampilan."""
    ys = ys.copy()
    lo, hi = batas_y
    ys[(ys < lo) | (ys > hi)] = np.nan
    # Lompatan besar dengan tanda berbeda di dua titik bertetangga = asimtot -> putus
    dy = np.abs(np.diff(ys))
    ambang = 0.5 * (hi - lo)
    lompat = np.where((dy > ambang) & (np.sign(ys[:-1]) != np.sign(ys[1:])))[0]
    ys[lompat] = np.nan
    return ys


def _jendela_y(daftar_y: list) -> tuple:
    """Pilih rentang sumbu-y yang wajar dari persentil data (tahan terhadap asimtot)."""
    semua = np.concatenate([y[np.isfinite(y)] for y in daftar_y if np.isfinite(y).any()] or [np.array([0.0])])
    if semua.size == 0:
        return -1.0, 1.0
    p_lo, p_hi = np.percentile(semua, [3, 97])
    rentang = max(p_hi - p_lo, 1e-9)
    # Pakai min/max sebenarnya bila datanya halus (tidak ada nilai ekstrem)
    mn, mx = float(np.min(semua)), float(np.max(semua))
    if (mx - mn) <= 6 * rentang:
        pad = 0.08 * max(mx - mn, 1e-9)
        return mn - pad, mx + pad
    pad = 0.6 * rentang
    return float(p_lo - pad), float(p_hi + pad)


def buat_grafik(
    f: sp.Expr,
    xmin: float,
    xmax: float,
    *,
    turunan: sp.Expr | None = None,
    antiturunan: sp.Expr | None = None,
    titik: tuple | None = None,        # (x, y, label) -> penanda titik
    area: tuple | None = None,         # (a, b) -> arsir area di bawah kurva
    garis_vertikal: float | None = None,
    judul: str = "",
) -> go.Figure:
    """Bangun Figure Plotly untuk f(x) pada [xmin, xmax] (+ lapisan opsional)."""
    if not (np.isfinite(xmin) and np.isfinite(xmax)):
        raise InputError("Rentang grafik harus bilangan berhingga.")
    if xmin >= xmax:
        raise InputError("Rentang grafik tidak valid: nilai x minimum harus lebih kecil dari x maksimum.")
    if xmax - xmin > 1e6:
        raise InputError("Rentang grafik terlalu lebar (maksimal 1.000.000).")

    xs = np.linspace(xmin, xmax, JUMLAH_TITIK)
    y_f = _hitung_y(f, xs)
    lapisan = [("f(x)", y_f, WARNA["f"], "solid")]
    if turunan is not None:
        lapisan.append(("turunan", _hitung_y(turunan, xs), WARNA["turunan"], "dash"))
    if antiturunan is not None:
        lapisan.append(("F(x) (C=0)", _hitung_y(antiturunan, xs), WARNA["antiturunan"], "dot"))

    # Jendela y dihitung dari f (dan lapisan lain agar semuanya terlihat)
    lo, hi = _jendela_y([y for _, y, _, _ in lapisan])
    if lo == hi:
        lo, hi = lo - 1, hi + 1

    fig = go.Figure()
    if area is not None:
        a, b = area
        a_ = xmin if a == -sp.oo else max(float(a), xmin)
        b_ = xmax if b == sp.oo else min(float(b), xmax)
        if a_ < b_:
            m = (xs >= a_) & (xs <= b_)
            ya = _potong_asimtot(xs[m], y_f[m], (lo, hi))
            fig.add_trace(go.Scatter(x=xs[m], y=ya, mode="lines", line=dict(width=0), fill="tozeroy",
                                     fillcolor=WARNA["area"], name="area", hoverinfo="skip", showlegend=False))

    nama_tampil = {"f(x)": "f(x)", "turunan": "turunan", "F(x) (C=0)": "F(x) (C=0)"}
    for nama, y, warna, gaya in lapisan:
        y_plot = _potong_asimtot(xs, y, (lo, hi))
        fig.add_trace(go.Scatter(x=xs, y=y_plot, mode="lines", name=nama_tampil[nama],
                                 line=dict(color=warna, width=2.4, dash=gaya), connectgaps=False,
                                 hovertemplate="x=%{x:.4g}<br>y=%{y:.5g}<extra>" + nama + "</extra>"))

    if titik is not None:
        tx, ty, label = titik
        fig.add_trace(go.Scatter(x=[tx], y=[ty], mode="markers+text", text=[label], textposition="top right",
                                 marker=dict(size=10, color="#e03131", line=dict(width=2, color="white")),
                                 name=label, showlegend=False))
    if garis_vertikal is not None:
        fig.add_vline(x=garis_vertikal, line=dict(color="#868e96", dash="dot"))

    fig.update_layout(
        title=dict(text=judul, x=0.0, font=dict(size=15)),
        template="plotly_white",
        height=470,
        margin=dict(l=10, r=10, t=50 if judul else 20, b=10),
        hovermode="x unified",
        legend=dict(orientation="h", y=1.08, x=1, xanchor="right"),
        xaxis=dict(range=[xmin, xmax], zeroline=True, zerolinecolor="#adb5bd", title="x"),
        yaxis=dict(range=[lo, hi], zeroline=True, zerolinecolor="#adb5bd", title="y"),
    )
    return fig
