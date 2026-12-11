# apply_fix.py V8 READONLY - jangan ubah graphics.c sama sekali
# Pelajaran dari log V7:
#  FIXME di graphics.c ada di dalam:
#    if (fill->blendcount) { static int once; if (!once++) FIXME("path gradient blend..."); }
#  V7 mengganti baris FIXME jadi komentar, sehingga tinggal:
#    if (!once++)  /* komentar */;
#    }  <- error: expected expression before '}' di baris 1427
#  Jadi V7 gagal compile BUKAN karena Configure, tapi karena patch graphics.c merusak 'if' itu.
#  Dan yang lebih penting: FIXME itu HANYA peringatan, bukan jalan buntu.
#  Setelah FIXME, kode di bawahnya TETAP jalan: ClonePath, Transform, Flatten,
#  lalu loop isi segitiga center -> surround. Jadi hitamnya BUKAN karena FIXME.
# V8: brush.c = PERSIS V5 (hijau). graphics.c = HANYA cetak SELURUH case
# BrushTypePathGradient di brush_fill_pixels ke CI log, supaya V9 bisa ditulis
# tepat dari kode aslinya. Tidak ada satu huruf pun logika yang diubah.
import sys
brush_path = sys.argv[1]
gfx_path = sys.argv[2] if len(sys.argv) > 2 else None
src = open(brush_path, encoding='utf-8', errors='ignore').read()
src = src.replace('/* MIFQ_LINEAR_FIX: placeholder V3 - jalur patch sudah jalan, perbaikan gradient menyusul setelah build hijau */\nstatic void mifq_linear_fix_marker(void) {}\n', '')
src = src.replace('/* MIFQ_LINEAR_FIX: placeholder V4 - jalur patch sudah jalan, perbaikan gradient menyusul setelah build hijau */\nstatic void mifq_linear_fix_marker(void) {}\n', '')
if 'MIFQ_LINEAR_FIX_V5' in src:
    print('V5 sudah diterapkan, skip brush')
else:
    def must_replace(old, new):
        global src
        if old not in src:
            print('GAGAL: tidak ketemu:', repr(old)); sys.exit(1)
        src = src.replace(old, new, 1); print('OK:', repr(old))
    must_replace('(*line)->blendcount = 1;', '(*line)->blendcount = 2; /* MIFQ_LINEAR_FIX_V5 */')
    must_replace('(*line)->blendfac = heap_alloc_zero(sizeof(REAL));', '(*line)->blendfac = heap_alloc_zero(2 * sizeof(REAL));')
    must_replace('(*line)->blendpos = heap_alloc_zero(sizeof(REAL));', '(*line)->blendpos = heap_alloc_zero(2 * sizeof(REAL));')
    must_replace('(*line)->blendfac[0] = 1.0f;', '(*line)->blendfac[0] = 0.0f;\n    (*line)->blendfac[1] = 1.0f;')
    must_replace('(*line)->blendpos[0] = 1.0f;', '(*line)->blendpos[0] = 0.0f;\n    (*line)->blendpos[1] = 1.0f;')
    open(brush_path, 'w', encoding='utf-8').write(src)
    print('MIFQ V5 brush.c OK')
if gfx_path:
    g = open(gfx_path, encoding='utf-8', errors='ignore').read()
    start = g.find('case BrushTypePathGradient:')
    if start == -1:
        print('GAGAL: case BrushTypePathGradient tidak ketemu'); sys.exit(1)
    # cari 'case ' berikutnya setelah start+100, atau 'default:'
    end = g.find('\n    case ', start+100)
    if end == -1:
        end = start + 12000
    print('--- FULL case BrushTypePathGradient di brush_fill_pixels (untuk V9) ---')
    print(g[start:end])
    print('--- AKHIR case PathGradient ---')
    if 'MIFQ_V8_READONLY' not in g:
        g = '/* MIFQ_V8_READONLY: V8 tidak mengubah graphics.c, hanya cetak case PathGradient untuk V9 */\n' + g
        open(gfx_path, 'w', encoding='utf-8').write(g)
print('SELESAI V8 READONLY')
