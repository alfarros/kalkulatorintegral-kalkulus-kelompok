# ∫ Kalkulator Kalkulus

Aplikasi web untuk tugas kuliah: menghitung **turunan, integral tak tentu, integral tentu, limit, evaluasi fungsi**,
dan **grafik**, lengkap dengan **langkah penyelesaian** yang bisa dibaca mahasiswa.

Stack: Python 3.10+ · SymPy · Streamlit · Plotly (LaTeX via `st.latex`).

## Struktur folder

```
kalkulator_kalkulus/
├── app.py                    # UI Streamlit (hanya tampilan)
├── requirements.txt
├── pytest.ini
├── core/                     # logika kalkulus (tanpa Streamlit)
│   ├── model.py              # dataclass Hasil/Langkah, exception, batas waktu
│   ├── parser.py             # parsing input yang aman (tanpa eval mentah)
│   ├── calculus.py           # API: turunan, integral, limit, evaluasi
│   ├── langkah_turunan.py    # langkah turunan (power/product/quotient/chain)
│   ├── langkah_integral.py   # langkah integral (rumus dasar/substitusi/parsial)
│   ├── langkah_limit.py      # langkah limit (substitusi/faktorisasi/L'Hôpital/...)
│   └── plotting.py           # grafik Plotly
└── tests/
    └── test_kalkulus.py      # 76 tes otomatis
```

## Cara menjalankan

```powershell
pip install -r requirements.txt
streamlit run app.py
```

Menjalankan tes: `pytest -v`

## Penulisan input

| Ditulis | Arti |
|---|---|
| `x^2`, `x**2` | x kuadrat |
| `2x`, `2*x` | perkalian |
| `sqrt(x)` | akar kuadrat |
| `e^x`, `exp(x)` | eksponensial |
| `ln(x)`, `log(x)` | logaritma natural (`log10`, `log2` tersedia) |
| `sin`, `cos`, `tan`, `cot`, `sec`, `csc`, `asin`, `acos`, `atan`, `sinh`, `cosh`, `tanh` | trigonometri |
| `abs(x)` | nilai mutlak |
| `pi`, `e` | konstanta |
| `oo`, `-oo` | tak hingga (untuk batas / titik limit) |

Tulis `*` antara variabel dan fungsi: `x*sin(x)` (bukan `xsin(x)`).

## Keamanan input

Teks pengguna tidak pernah dikirim ke `eval()` mentah. `core/parser.py` memakai berlapis:
batas panjang, whitelist karakter, whitelist nama (fungsi/konstanta/`x`), `parse_expr` dengan `global_dict`
terbatas tanpa `__builtins__`, serta penolakan "bom pangkat" (mis. `9^9^9`). Semua perhitungan berjalan dengan
batas waktu, dan semua galat dikonversi menjadi pesan `st.error` / `st.warning` — tidak ada traceback ke pengguna.

## Contoh pengujian (soal → hasil yang diharapkan)

Semua sudah otomatis di `tests/test_kalkulus.py` (`pytest -v`).

| # | Operasi | Soal | Hasil yang diharapkan |
|---|---|---|---|
| 1 | Turunan | d/dx [x² + sin x] | 2x + cos x |
| 2 | Turunan (perkalian) | d/dx [x·eˣ] | (x + 1)eˣ |
| 3 | Turunan (hasil bagi) | d/dx [sin x / x] | (x cos x − sin x)/x² |
| 4 | Turunan (rantai) | d/dx [sin(x²)] | 2x cos(x²) |
| 5 | Turunan ke-2 | d²/dx² [x⁴] | 12x² |
| 6 | Integral tak tentu (parsial) | ∫ x eˣ dx | (x − 1)eˣ + C |
| 7 | Integral tak tentu (substitusi) | ∫ 2x e^(x²) dx | e^(x²) + C |
| 8 | Integral tentu | ∫₀³ x² dx | 9 |
| 9 | Integral tentu | ∫₀^π sin x dx | 2 |
| 10 | Integral tak wajar | ∫₁^∞ 1/x² dx | 1 |
| 11 | Integral tak wajar | ∫₀¹ ln x dx | −1 |
| 12 | Integral divergen | ∫₀¹ 1/x dx | divergen ke +∞ (peringatan) |
| 13 | Limit (faktorisasi) | lim x→1 (x² − 1)/(x − 1) | 2 |
| 14 | Limit (L'Hôpital) | lim x→0 sin x / x | 1 |
| 15 | Limit di tak hingga | lim x→∞ (3x² + 2x)/(x² + 1) | 3 |
| 16 | Limit sepihak | lim x→0⁺ 1/x ; lim x→0⁻ 1/x | +∞ ; −∞ (dua arah: tidak ada) |
| 17 | Limit bentuk 1^∞ | lim x→∞ (1 + 1/x)ˣ | e |
| 18 | Limit ∞ − ∞ | lim x→∞ (√(x² + x) − x) | 1/2 |
| 19 | Evaluasi | f(x) = x² + 1 di x = 2 | 5 |
| 20 | Error | f(x) = 1/x di x = 0 | pesan "tidak terdefinisi" |
| 21 | Error | input `__import__('os')`, `y^2`, `sin(x` | ditolak dengan pesan jelas |

## Keterbatasan

- **Hanya satu variabel (x).** Tidak ada fungsi multivariabel, turunan parsial, atau integral lipat.
- **Integral tanpa bentuk tertutup** (mis. ∫ xˣ dx) tidak punya antiturunan elementer. Integral tentunya
  dihampiri secara numerik dan ditandai jelas sebagai pendekatan; integral tak tentunya hanya berupa peringatan.
- **Langkah otomatis tidak selalu rinci.** Langkah integral berasal dari `sympy.integrals.manualintegrate`;
  bila SymPy tidak menyediakan langkah, ditampilkan penjelasan umum + hasil `sp.integrate`. Langkah limit
  yang tidak bisa dijelaskan manual (mis. `tan x` di π/2, teorema apit/squeeze) memakai penjelasan umum
  "metode deret (Gruntz)". Hasil akhir tetap berasal dari SymPy.
- **Metode limit manual terbatas**: substitusi, faktorisasi, bagi pangkat tertinggi, kali sekawan,
  penyamaan penyebut, L'Hôpital (maks. 4 kali), dan logaritma untuk bentuk berpangkat.
- **Langkah turunan** dibuat dari struktur pohon ekspresi; turunan ke-2 dan seterusnya ditampilkan ringkas.
  Orde dibatasi maks. 10.
- Integral `log(x)` mengikuti keluaran SymPy (`ln x`); untuk x negatif maknanya `ln|x|`.
- Integral tak wajar dengan titik tak kontinu dihitung dengan memecah interval dan limit antiturunan;
  nilai utama Cauchy tidak dipakai (mis. ∫₋₁¹ 1/x dx dinyatakan divergen).
- Input berupa bilangan real; hasil kompleks (mis. √(−4)) hanya ditandai sebagai peringatan di fitur evaluasi.
- Batas waktu hitung 25 detik per operasi. Thread yang kehabisan waktu tidak bisa dihentikan paksa oleh Python,
  sehingga tetap berjalan di latar belakang sampai selesai.
- Batas keamanan: panjang input ≤ 200 karakter, pangkat numerik ≤ 1000.

## Saran pengembangan lanjutan

1. Dukungan multivariabel (turunan parsial, gradien, integral lipat) dan persamaan diferensial sederhana.
2. Deret Taylor/Maclaurin dengan grafik hampiran, serta uji konvergensi deret.
3. Langkah integral lebih kaya: pecahan parsial dan substitusi trigonometri dengan penjelasan manual.
4. Ekspor langkah ke PDF/LaTeX untuk laporan tugas, dan riwayat perhitungan.
5. Mode "latihan": aplikasi memberi soal acak, mahasiswa menjawab, lalu dicek otomatis.
6. Pemrosesan di proses terpisah (multiprocessing) agar perhitungan berat bisa dibatalkan sungguhan.
7. Input rumus dengan editor visual (MathLive) dan dukungan `|x|`, `∛`, serta notasi `d/dx`.
8. Internasionalisasi (ID/EN) dan mode gelap/terang yang mengikuti tema.
