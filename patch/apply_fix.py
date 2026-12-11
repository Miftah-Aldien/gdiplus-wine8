# apply_fix.py V8.1 READONLY - betulkan cetak V8
# Kesalahan V8: g.find('case BrushTypePathGradient:') mengambil kemunculan
# PERTAMA di graphics.c, yaitu di get_gdi_brush_color(), bukan di
# brush_fill_pixels(). Fungsi itu cuma:
#   case BrushTypePathGradient: argb = grad->centercolor; break;
# Jadi log V8 TIDAK berisi kode isi PathGradient yang sebenarnya.
# V8.1: cari 'brush_fill_pixels' dulu, lalu 'case BrushTypePathGradient:'
# SETELAH itu, cetak dari 'static GpStatus brush_fill_pixels' sampai
# fungsi 'static' berikutnya. graphics.c TIDAK diubah logikanya.
import sys
brush_path = sys.argv[1]
gfx_path = sys.argv[2] if len(sys.argv) > 2 else None
src = open(brush_path, encoding='utf-8', errors='ignore').read()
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
    func = g.find('brush_fill_pixels(GpGraphics')
    if func == -1:
        print('GAGAL: brush_fill_pixels tidak ketemu'); sys.exit(1)
    start = g.rfind('static', 0, func)
    case_pos = g.find('case BrushTypePathGradient:', func)
    if case_pos == -1:
        print('GAGAL: case PathGradient di dalam brush_fill_pixels tidak ketemu'); sys.exit(1)
    end = g.find('\nstatic ', case_pos)
    if end == -1:
        end = start + 20000
    print('--- V8.1 FULL brush_fill_pixels, case PathGradient di offset', case_pos - start, '---')
    print(g[start:end])
    print('--- AKHIR brush_fill_pixels ---')
    if 'MIFQ_V81_READONLY' not in g:
        g = '/* MIFQ_V81_READONLY: V8.1 tidak mengubah graphics.c, hanya cetak brush_fill_pixels yang benar untuk V9 */\n' + g
        open(gfx_path, 'w', encoding='utf-8').write(g)
print('SELESAI V8.1 READONLY')
