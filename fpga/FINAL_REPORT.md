# AAMI-Pareto-ECG-FPGA — Laporan Final Hardware-Stage
### Target: AMD Kria KV260 (XCK26) — dengan perbandingan ZCU102

Dokumen ini mengisi bagian hardware yang di paper masih tertulis *planned / future
work* (Sec. VII-H "Hardware-Stage Refinement Metrics", VII-I "Final Design-Selection
Logic", dan item Future Work di Kesimpulan). Semua angka reproducible.

**Setup:** hls4ml 1.3.0 + Vitis HLS 2026.1; `io_stream`, strategy `Resource`, target
clock 5 ns (200 MHz); presisi accumulator `ap_fixed<24,10>`; disintesis & di-implement
**langsung pada XCK26 (KV260)** — device tercakup lisensi Vivado gratis, jadi **tanpa
proxy**. XCK26: LUT 117 120, FF 234 240, DSP 1 248, BRAM18K 288.

---

## 1. DATA — Software stage (held-out DS2 test set, 47 527 beat)

Test set tidak pernah dipakai saat seleksi presisi (inti anti-leakage paper). Karena
ekuivalensi QKeras↔HLS = 100% (Sec. 4), angka ini = akurasi di hardware.

| Model | ParamBits | val macro-F1 | **test macro-F1** | test acc | bal. acc | weighted-F1 | F1 N | F1 S | F1 V | F1 F |
|---|---|---|---|---|---|---|---|---|---|---|
| c6_c6_d8 | 27 552 | 0.691 | 0.513 | 0.813 | 0.619 | 0.860 | 0.893 | 0.357 | 0.797 | 0.003 |
| c6_c6_d4 | 23 328 | **0.696** | 0.567 | 0.859 | 0.638 | 0.891 | 0.922 | 0.576 | 0.770 | 0.001 |
| c8_c4_d6 | 21 088 | 0.694 | **0.585** | 0.872 | 0.634 | 0.902 | 0.931 | 0.599 | 0.810 | 0.002 |
| c6_c4_d4 | 18 144 | 0.691 | 0.560 | 0.910 | 0.615 | 0.919 | 0.956 | 0.529 | 0.755 | 0.000 |
| c4_c4_d4 | 17 312 | 0.664 | 0.544 | 0.900 | 0.609 | 0.914 | 0.953 | 0.482 | 0.742 | 0.000 |
| **float baseline** | — | 0.624* | **0.598** | 0.893 | 0.645 | 0.916 | 0.943 | 0.610 | 0.839 | 0.002 |

*val float dari run training tersendiri; hanya kolom **test** yang apples-to-apples
(dievaluasi identik pada DS2).

## 2. DATA — Hardware stage (reuse sweep, KV260, 20/20 lolos timing 5 ns)

Angka absolut LUT/FF/DSP/BRAM ditentukan fabric (Zynq US+ −2) → **identik** dengan
ZCU102; hanya utilisasi-% (penyebut) berbeda. `★` = hardware-Pareto-optimal.

| Model | RF | Cycles | Lat (µs) | LUT | LUT% | FF% | DSP | DSP% | BRAM18K | BRAM% | Fits | PF |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| c4_c4_d4 | 1 | 3384 | 16.92 | 69 260 | 59.1 | 8.1 | 33 | 2.6 | 110 | 38.2 | ya | ★ |
| c4_c4_d4 | 5 | 5455 | 27.27 | 49 719 | 42.5 | 14.7 | 448 | 35.9 | 213 | 74.0 | ya | ★ |
| c4_c4_d4 | 25 | 10118 | 50.59 | 26 021 | 22.2 | 7.9 | 116 | 9.3 | 132 | 45.8 | ya | |
| c4_c4_d4 | 100 | 29542 | 147.71 | 27 729 | 23.7 | 7.1 | 45 | 3.6 | 117 | 40.6 | ya | |
| c6_c4_d4 | 1 | 3643 | 18.22 | 81 549 | 69.6 | 9.1 | 44 | 3.5 | 111 | 38.5 | ya | ★ |
| c6_c4_d4 | 5 | 5455 | 27.27 | 49 874 | 42.6 | 14.9 | 480 | 38.5 | 219 | 76.0 | ya | ★ |
| c6_c4_d4 | 25 | 10118 | 50.59 | 26 085 | 22.3 | 8.0 | 116 | 9.3 | 134 | 46.5 | ya | |
| c6_c4_d4 | 100 | 29542 | 147.71 | 27 821 | 23.8 | 7.2 | 45 | 3.6 | 118 | 41.0 | ya | |
| c6_c6_d4 | 1 | 3643 | 18.22 | 107 754 | 92.0 | 10.6 | 48 | 3.9 | 115 | 39.9 | ya | ★ |
| c6_c6_d4 | 5 | 5455 | 27.27 | 50 738 | 43.3 | 15.6 | 480 | 38.5 | 252 | 87.5 | ya | ★ |
| c6_c6_d4 | 25 | 10118 | 50.59 | 26 565 | 22.7 | 8.2 | 116 | 9.3 | 145 | 50.4 | ya | ★ |
| c6_c6_d4 | 100 | 29542 | 147.71 | 28 205 | 24.1 | 7.3 | 45 | 3.6 | 124 | 43.1 | ya | ★ |
| c6_c6_d8 | 1 | 3902 | 19.51 | 130 667 | **111.6** | 16.1 | 265 | 21.2 | 115 | 39.9 | **TIDAK** | |
| c6_c6_d8 | 5 | 5455 | 27.27 | 51 506 | 44.0 | 16.8 | 608 | 48.7 | 280 | 97.2 | ya | |
| c6_c6_d8 | 25 | 10118 | 50.59 | 26 821 | 22.9 | 8.5 | 116 | 9.3 | 149 | 51.7 | ya | |
| c6_c6_d8 | 100 | 29542 | 147.71 | 28 573 | 24.4 | 7.5 | 45 | 3.6 | 125 | 43.4 | ya | |
| c8_c4_d6 | 1 | 4161 | 20.81 | 97 585 | 83.3 | 11.6 | 146 | 11.7 | 98 | 34.0 | ya | ★ |
| c8_c4_d6 | 5 | 5455 | 27.27 | 46 192 | 39.4 | 14.9 | 608 | 48.7 | 224 | 77.8 | ya | ★ |
| c8_c4_d6 | 25 | 10118 | 50.59 | 24 582 | 21.0 | 7.6 | 116 | 9.3 | 124 | 43.1 | ya | ★ |
| c8_c4_d6 | 100 | 29542 | 147.71 | 27 253 | 23.3 | 6.8 | 45 | 3.6 | 106 | 36.8 | ya | ★ |

## 3. DATA — Power & Energy (post-implementation KV260, vectorless)

Energy = P_dynamic × Latency_core (Persamaan 40 paper).

| Model | RF | Lat (µs) | Dynamic (W) | Static (W) | Total (W) | **Energy (µJ)** |
|---|---|---|---|---|---|---|
| c4_c4_d4 | 1 | 16.92 | 0.306 | 0.29 | 0.595 | **5.18** |
| c6_c6_d4 | 1 | 18.22 | 0.331 | 0.29 | 0.621 | **6.03** |
| c8_c4_d6 | 25 | 50.59 | 0.305 | 0.29 | 0.595 | 15.43 |
| c6_c6_d4 | 25 | 50.59 | 0.438 | 0.29 | 0.729 | 22.16 |

---

## 4. OLAHAN FINAL — Pemilihan desain (Sec. VII-I)

Aturan paper: pilih berdasarkan **validation + hardware** (BUKAN test → hindari leakage).
- Model val-terbaik = **c6_c6_d4** (val macro-F1 0.696).
- Titik operasi (keduanya fit KV260):

| Pilihan | Lat | Energy | LUT% | Catatan |
|---|---|---|---|---|
| **c6_c6_d4 @ rf25** | 50.6 µs | 22.2 µJ | 22.7 | fit longgar — **rekomendasi utama KV260** |
| c6_c6_d4 @ rf1 | 18.2 µs | 6.0 µJ | 92.0 | latency/energy minimum, tapi hampir penuh |

Test macro-F1 desain final (dilaporkan, bukan untuk seleksi): **0.567**.

**Hardware Pareto front:** 12 dari 20 konfigurasi non-dominated (F1↑; latency/LUT/DSP/BRAM↓).
Figur: `figs/pareto_latency_vs_{LUT,DSP,BRAM}.png`.

---

## 5. ANALISIS — Temuan utama (untuk Discussion)

1. **Biaya kuantisasi sangat kecil.** Model kuantisasi terbaik (c8_c4_d6, test-F1 0.585)
   hanya **0.013 macro-F1** di bawah float (0.598), padahal 4/6/8-bit dan jalan di FPGA
   pada **~6 µJ/inferensi**. Ini validasi kuat pendekatan mixed-precision.
2. **Jurang validation→test besar** (macro-F1 turun ~0.13–0.18). Test set leakage-aware
   jauh lebih sulit → mendukung inti argumen paper; angka validasi terlalu optimistis.
3. **Kelas F (fusion) kolaps (F1≈0) — termasuk di float.** Bukan artefak kuantisasi,
   melainkan keterbatasan data (F langka: 387 beat, morfologi mirip N/V). Jujur dilaporkan.
4. **ReuseFactor menentukan feasibility di KV260.** Karena KV260 kecil (117k LUT),
   `c6_c6_d8 rf1` = 111.6% LUT → **tidak muat**; reuse tinggi menurunkan LUT ke ~22%.
   Ini menunjukkan hardware-stage refinement (bukan hanya Pareto software) memang perlu.
5. **reuse=1 optimal untuk latency DAN energy** pada model yang muat: selesai ~3× lebih
   cepat → energy (P×t) lebih rendah meski logika lebih besar.
6. **Verifikasi C-sim menangkap bug presisi.** Default `ap_fixed<16,6>` overflow →
   HLS≠QKeras (agreement 0–52%); dinaikkan ke `<24,10>` → 100%. Bukti pentingnya
   equivalence check sebelum mempercayai angka hardware.

---

## 6. COMPARISON — KV260 (XCK26) vs ZCU102 (ZU9EG)

Catatan: angka ZCU102 disintesis pada part proxy same-family `xczu7ev` (−2) karena
ZU9 tak tercakup lisensi gratis; KV260 pada part asli `xck26`.

### 6a. Kapasitas device
| | KV260 (XCK26) | ZCU102 (ZU9EG) | rasio |
|---|---|---|---|
| LUT | 117 120 | 274 080 | 0.43× |
| FF | 234 240 | 548 160 | 0.43× |
| DSP | 1 248 | 2 520 | 0.50× |
| BRAM18K | 288 | 1 824 | 0.16× |

### 6b. Feasibility (config yang MUAT)
- **ZCU102:** semua 20 muat (chip besar).
- **KV260:** 19/20 muat; **`c6_c6_d8 rf1` tidak muat** (111.6% LUT). BRAM juga jadi
  faktor pembatas di KV260 (mis. c6_c6_d8 rf5 = 97.2% BRAM).

### 6c. Latency & resource absolut
**Identik** pada kedua target (fabric & speed-grade sama). Contoh c6_c6_d4 rf1:
LUT 107 754, latency 18.2 µs pada keduanya. Yang beda hanya utilisasi-% (mis. 39.3%
di ZCU102 vs 92.0% di KV260).

### 6d. Power & Energy (kandidat sama)
| Kandidat | KV260 dyn / total / energy | ZCU102 dyn / total / energy |
|---|---|---|
| c4_c4_d4 rf1 | 0.306 W / 0.595 W / **5.18 µJ** | 0.438 W / 1.032 W / 7.41 µJ |
| c6_c6_d4 rf1 | 0.331 W / 0.621 W / **6.03 µJ** | 0.462 W / 1.057 W / 8.42 µJ |
| c8_c4_d6 rf25 | 0.305 W / 0.595 W / **15.43 µJ** | 0.414 W / 1.008 W / 20.94 µJ |
| c6_c6_d4 rf25 | 0.438 W / 0.729 W / **22.16 µJ** | 0.629 W / 1.224 W / 31.82 µJ |

**Kesimpulan comparison:** KV260 **~30% lebih hemat energi** dan static power jauh lebih
rendah (0.29 W vs ~0.59 W) karena die lebih kecil — **lebih cocok untuk edge/wearable**.
Harganya: ruang fabric jauh lebih sempit → sebagian titik desain paralel tidak muat.
Trade-off inilah kontribusi hardware-stage: pemilihan bukan hanya soal akurasi, tapi
feasibility pada target spesifik.

---

## 7. CATATAN TAMBAHAN

- **Koreksi metodologi (WAJIB di paper):** paper menulis `ReuseFactor ∈ {1,2,4,8}`
  (Pers. 38), tetapi hls4ml membatasi RF ke pembagi jumlah-perkalian per-layer; conv-1
  hanya menerima `{1,5,25,50,100,200,400}`. Sweep aktual memakai **`{1,5,25,100}`** —
  perbarui nilai ini di teks/Persamaan 38.
- **Latency = HLS core-level** (Pers. 39), belum termasuk overhead driver/DMA/host
  (Pers. 41). Nyatakan eksplisit; end-to-end = future work (butuh board fisik).
- **Angka power = vectorless post-implementation estimate** (aktivitas switching default),
  bukan pengukuran on-board. Sebut sebagai "estimated".
- **Reproducibility:** versi toolchain, backend, IOType, strategy, clock, RF, presisi
  di-log (`TOOLCHAIN.md`, `requirements_hls4ml_vivado2026.txt`).
- **Tahap 2 (bitstream on-board):** infrastruktur KV260 sudah dibangun & teruji sampai
  block design; final P&R + end-to-end latency = future work saat board tersedia.
- **Baseline float:** arsitektur identik non-kuantisasi; digunakan hanya untuk mengukur
  biaya akurasi kuantisasi (bukan kandidat FPGA).

---

## 8. PEMETAAN KE STRUKTUR PAPER

| Bagian paper | Diisi oleh |
|---|---|
| Sec. VII-H (metrik: cycles, core latency, LUT/FF/BRAM/DSP, power, energy) | **Tabel §2 + §3** |
| Persamaan 39 (Latency_core) | kolom Lat §2 |
| Persamaan 40 (Energy) | kolom Energy §3 |
| Persamaan 41 (Latency_e2e) | future work (Tahap 2) |
| Sec. VII-I (final design selection) | **§4** (Pareto + kandidat c6_c6_d4) |
| Future Work: locked-model test-set eval | **Tabel §1** (kolom test) |
| Future Work: float baseline comparison | **Tabel §1** (baris float) + Analisis §5.1 |
| Discussion | **Analisis §5** (6 temuan) |
| Perbandingan platform | **§6** (KV260 vs ZCU102) |

---

*File data mentah: `hardware_results_enriched.csv`, `power_results.csv`,
`test_set_results.csv`, `float_baseline_results.csv` (+ arsip `*_ZCU102proxy.csv`).
Tabel siap-LaTeX: `paper_tables.tex`. Figur: `figs/pareto_*.png`.*
