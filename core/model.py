"""
Model data bersama + pengaman waktu hitung.

Semua modul core memakai struktur ini sehingga UI (app.py) cukup
menampilkan objek `Hasil` tanpa tahu detail perhitungannya.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

import sympy as sp

# Variabel tunggal yang didukung aplikasi.
X = sp.Symbol("x", real=True)


# --------------------------------------------------------------------------
# Exception: pesan sudah berbahasa Indonesia & siap ditampilkan via st.error
# --------------------------------------------------------------------------
class KalkulusError(Exception):
    """Kesalahan yang pesannya aman/mudah dibaca pengguna."""


class InputError(KalkulusError):
    """Input pengguna (fungsi, batas, titik) tidak valid."""


class HitungError(KalkulusError):
    """Perhitungan gagal / tidak terdefinisi / divergen."""


class WaktuHabisError(KalkulusError):
    """Perhitungan melewati batas waktu."""


# --------------------------------------------------------------------------
# Struktur hasil
# --------------------------------------------------------------------------
@dataclass
class Langkah:
    """Satu langkah penyelesaian.

    judul : judul singkat langkah (teks biasa)
    teks  : penjelasan (markdown)
    rumus : daftar string LaTeX, masing-masing ditampilkan dengan st.latex
    level : kedalaman (0 = langkah utama, 1+ = sub-langkah)
    """

    judul: str
    teks: str = ""
    rumus: list = field(default_factory=list)
    level: int = 0


@dataclass
class Hasil:
    """Hasil satu operasi kalkulus."""

    operasi: str                      # mis. "Turunan"
    fungsi: Any                       # ekspresi SymPy input
    hasil: Any                        # ekspresi/nilai SymPy hasil
    persamaan_latex: str              # mis. r"\frac{d}{dx}(...) = ..."
    langkah: list = field(default_factory=list)
    peringatan: list = field(default_factory=list)
    metode: list = field(default_factory=list)   # ringkasan aturan/metode
    numerik: Optional[str] = None     # nilai pendekatan desimal (jika ada)
    info: dict = field(default_factory=dict)     # data tambahan utk grafik


# --------------------------------------------------------------------------
# Batas waktu: SymPy kadang sangat lama untuk ekspresi tertentu.
# --------------------------------------------------------------------------
def jalankan_dengan_batas_waktu(fungsi: Callable, detik: float = 25.0):
    """Jalankan `fungsi()` di thread terpisah; lempar WaktuHabisError bila lewat batas.

    Catatan: thread Python tidak bisa dibunuh paksa, jadi thread yang
    kehabisan waktu dibiarkan selesai sendiri di latar belakang (daemon).
    """
    wadah: dict = {}

    def _kerja():
        try:
            wadah["nilai"] = fungsi()
        except BaseException as exc:  # noqa: BLE001 - diteruskan ke pemanggil
            wadah["galat"] = exc

    try:
        threading.stack_size(32 * 1024 * 1024)  # tumpukan besar utk rekursi SymPy
    except (ValueError, RuntimeError):
        pass
    t = threading.Thread(target=_kerja, daemon=True)
    t.start()
    t.join(detik)
    if t.is_alive():
        raise WaktuHabisError(
            f"Perhitungan melebihi batas waktu {detik:.0f} detik. "
            "Coba sederhanakan fungsi atau kurangi kerumitannya."
        )
    if "galat" in wadah:
        raise wadah["galat"]
    return wadah.get("nilai")
