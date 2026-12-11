# apply_fix.py - V5 REAL FIX, dari log asli 11:53
# Isi asli create_line_brush() di dlls/gdiplus/brush.c Wine 8.0 (dari grep log):
#   line 308: (*line)->blendcount = 1;
#   line 309: (*line)->blendfac = heap_alloc_zero(sizeof(REAL));
#   line 310: (*line)->blendpos = heap_alloc_zero(sizeof(REAL));
#   line 321: (*line)->blendfac[0] = 1.0f;
#   line 322: (*line)->blendpos[0] = 1.0f;
#
# Masalah: blend HANYA 1 titik, di posisi 1.0, faktor 1.0.
# Saat GDI+ interpolasi gradient, tidak ada titik awal 0.0,
# jadi perhitungan t jatuh / tidak terdefinisi -> di Explorer++
# hasilnya hitam (semua pixel dianggap t=0 / warna 0).
# Native Win7 memakai 2 titik: 0.0 -> 0.0, 1.0 -> 1.0.
#
# Perbaikan V5: ubah jadi 2 titik.
import sys
path = sys.argv[1]
src = open(path, encoding='utf-8', errors='ignore').read()
# Hapus placeholder V3/V4 kalau ada
src = src.replace('/* MIFQ_LINEAR_FIX: placeholder V3 - jalur patch sudah jalan, perbaikan gradient menyusul setelah build hijau */\nstatic void mifq_linear_fix_marker(void) {}\n', '')
src = src.replace('/* MIFQ_LINEAR_FIX: placeholder V4 - jalur patch sudah jalan, perbaikan gradient menyusul setelah build hijau */\nstatic void mifq_linear_fix_marker(void) {}\n', '')
if 'MIFQ_LINEAR_FIX_V5' in src:
    print('V5 sudah diterapkan, skip')
    sys.exit(0)

def must_replace(old, new):
    global src
    if old not in src:
        print('GAGAL: tidak ketemu:', repr(old))
        sys.exit(1)
    src = src.replace(old, new, 1)
    print('OK:', repr(old), '->', repr(new))

# 1. blendcount 1 -> 2
must_replace('(*line)->blendcount = 1;', '(*line)->blendcount = 2; /* MIFQ_LINEAR_FIX_V5 */')
# 2. alokasi 1 -> 2
must_replace('(*line)->blendfac = heap_alloc_zero(sizeof(REAL));', '(*line)->blendfac = heap_alloc_zero(2 * sizeof(REAL));')
must_replace('(*line)->blendpos = heap_alloc_zero(sizeof(REAL));', '(*line)->blendpos = heap_alloc_zero(2 * sizeof(REAL));')
# 3. titik 0: 1.0 -> 0.0, tambah titik 1: 1.0
must_replace('(*line)->blendfac[0] = 1.0f;', '(*line)->blendfac[0] = 0.0f;\n    (*line)->blendfac[1] = 1.0f;')
must_replace('(*line)->blendpos[0] = 1.0f;', '(*line)->blendpos[0] = 0.0f;\n    (*line)->blendpos[1] = 1.0f;')

open(path, 'w', encoding='utf-8').write(src)
print('MIFQ V5 diterapkan OK')
