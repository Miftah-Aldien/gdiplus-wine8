# apply_fix.py V9 - fix dari 2 file BARU (bukan file lama)
# FILE 1 - terminal BARU file659...bin, 1495 baris:
#  - GdipCreatePathGradientFromPath: HANYA 2x (bukan 14x seperti file lama)
#  - GdipFillPath / GdipFillRegion: HANYA 1x
#  - GdipCreateLineBrush: 0x
#  - GdipSetPathGradientBlend: 0x, PresetBlend: 0x, Focus: 0x, Gamma: 0x
#    -> aplikasi TIDAK PERNAH set blend. blendcount yang memicu FIXME
#    itu nilai DEFAULT dari pembuatan brush, bukan blend yang diminta aplikasi.
#  - GdipSetPathGradientCenterPoint: (0.00, 0.00) - center di pojok (0,0),
#    BUKAN di tengah rect 1303x90. Ini kunci masalahnya.
# FILE 2 - GitHub V8.1 file166...txt, build HIJAU, artifact ter-upload:
#  - Cetak FULL brush_fill_pixels SUDAH BENAR kali ini.
#  - Di case PathGradient, per segmen start->end:
#      center_distance = dy*(start.X-center.X) + dx*(center.Y-start.Y)
#      ...
#      distance = (...) / center_distance
#      argb = blend_colors(outer_color, centercolor, distance)
#  - Kalau center (0,0) terletak TEPAT di garis start-end (misal edge
#    atas rect (0,0)-(1303,0) atau edge kiri (0,0)-(0,90)), maka
#    center_distance = 0. Lalu distance = X / 0 = inf/NaN,
#    blend_colors(...) -> 0 (hitam). Segitiga degenerat (luas 0)
#    itu MENIMPA pixel yang sudah benar dari segitiga lain dengan hitam.
#    Itulah kenapa preview Display Window Colors / Explorer++ hitam solid,
#    padahal CenterColor putih/merah/kuning sudah diset dan Fill dipanggil.
# V9: lewati segmen degenerat itu. Kalau |center_distance| ~ 0, segitiga
#  center-start-end luasnya 0, tidak boleh menulis pixel apa pun.
#  'continue' di sini melompat ke segmen berikutnya (for i).
#  Tidak mengubah blend, tidak mengubah get_gdi_brush_color, tidak
#  mengubah FIXME. Satu baris pengaman, tepat di akar masalah.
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
            print('GAGAL brush: tidak ketemu:', repr(old)); sys.exit(1)
        src = src.replace(old, new, 1); print('OK brush:', repr(old))
    must_replace('(*line)->blendcount = 1;', '(*line)->blendcount = 2; /* MIFQ_LINEAR_FIX_V5 */')
    must_replace('(*line)->blendfac = heap_alloc_zero(sizeof(REAL));', '(*line)->blendfac = heap_alloc_zero(2 * sizeof(REAL));')
    must_replace('(*line)->blendpos = heap_alloc_zero(sizeof(REAL));', '(*line)->blendpos = heap_alloc_zero(2 * sizeof(REAL));')
    must_replace('(*line)->blendfac[0] = 1.0f;', '(*line)->blendfac[0] = 0.0f;\n    (*line)->blendfac[1] = 1.0f;')
    must_replace('(*line)->blendpos[0] = 1.0f;', '(*line)->blendpos[0] = 0.0f;\n    (*line)->blendpos[1] = 1.0f;')
    open(brush_path, 'w', encoding='utf-8').write(src)
    print('MIFQ V5 brush.c OK')
if not gfx_path:
    print('SELESAI V9 tanpa graphics.c'); sys.exit(0)
g = open(gfx_path, encoding='utf-8', errors='ignore').read()
func_idx = g.find('brush_fill_pixels(GpGraphics')
if func_idx == -1:
    print('GAGAL V9: brush_fill_pixels tidak ketemu'); sys.exit(1)
func_start = g.rfind('static', 0, func_idx)
func_end = g.find('\nstatic ', func_idx)
if func_end == -1: func_end = len(g)
func_text = g[func_start:func_end]
if 'case BrushTypePathGradient:' not in func_text:
    print('GAGAL V9: case PathGradient di brush_fill_pixels tidak ketemu'); sys.exit(1)
old = '            /* This is proportional to the distance from start-end line to center point. */\n            center_distance = dy * (start_point.X - center_point.X) +\n                dx * (center_point.Y - start_point.Y);'
if old not in g:
    print('GAGAL V9: pola center_distance tidak ketemu persis - jangan tebak')
    sys.exit(1)
new = old + '\n\n            /* MIFQ_V9: center tepat di garis start-end -> segitiga degenerat (luas 0). */\n            /* Kalau dipaksakan, distance = X / 0 = inf/NaN -> blend_colors -> hitam, */\n            /* dan menimpa pixel benar dari segitiga lain. Lewati segmen ini. */\n            if (fabs(center_distance) < 0.000001)\n                continue;'
g = g.replace(old, new, 1)
open(gfx_path, 'w', encoding='utf-8').write(g)
print('V9 OK: pengaman center_distance==0 disisipkan di case PathGradient')
print('SELESAI V9')
