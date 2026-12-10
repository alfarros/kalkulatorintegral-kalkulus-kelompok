# KalkulusKu — Kalkulator Integral 1 Variabel

Aplikasi web kalkulator integral 1 variabel ($x$) bergaya Mathway untuk tugas kuliah kalkulus. Mendukung integral tak tentu, integral tentu (termasuk batas tak hingga $-\infty$ hingga $+\infty$), aproksimasi numerik 6 desimal, deteksi divergensi, langkah penyelesaian terstruktur, dan grafik fungsi interaktif dengan area terarsir.

## Fitur Utama

- **Integral Tak Tentu**: Hasil simbolik lengkap dengan konstanta integrasi $+ C$ dan notasi $\ln|x|$.
- **Integral Tentu**: Mendukung batas angka, pecahan, `pi`, `e`, `-oo`, dan `+oo`, menampilkan hasil simbolik & numerik 6 desimal.
- **Deteksi Divergen & Non-Elementer**: Mendeteksi singularitas di dalam interval (misal $\int_{-1}^{1} \frac{1}{x}\,dx$ → *Divergen*) dan fungsi tanpa bentuk tertutup elementer (misal $\int_{0}^{1} e^{-x^2}\,dx$ → tetap menghitung aproksimasi numerik).
- **Pratinjau KaTeX Real-time**: Persamaan dirender otomatis saat mengetik (debounce 300ms).
- **Langkah Penyelesaian Terstruktur**: Stepper vertikal bernomor (Identifikasi, Rumus Dasar, Linearitas, Substitusi, Integral Parsial LIATE, Pecahan Parsial, Teorema Dasar Kalkulus, atau Aproksimasi Numerik).
- **Grafik Interaktif Plotly.js**: Menampilkan kurva $y = f(x)$, area terarsir pada $[a, b]$, penanda asimtot vertikal, dan kontrol rentang `x min` – `x max`.
- **Parsing Aman**: Validasi karakter, token, whitelist simbol/fungsi, dan AST Python sebelum `sympy.sympify` (tanpa `eval()` mentah).

## Teknologi

- **Backend**: Python 3.10+, Flask, SymPy (`mpmath`)
- **Frontend**: HTML5, CSS3 (CSS Variables, responsif mobile drawer), Vanilla JavaScript (`fetch`)
- **Visualisasi**: KaTeX (CDN), Plotly.js (CDN)

## Cara Menjalankan

```bash
pip install -r requirements.txt
python app.py
```

Buka browser dan kunjungi: `http://localhost:5000`

## Menjalankan Pengujian Otomatis

```bash
python tests/test_calculator.py
```
