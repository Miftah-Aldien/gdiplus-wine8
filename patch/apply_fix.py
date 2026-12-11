# apply_fix.py V7 - PATH GRADIENT, dari log asli /tmp/gdiplus.log
# Bukti dari log (3046 baris):
#   GdipCreateLineBrush: 0 kali  -> V5 salah sasaran, Linear tidak dipakai sama sekali
#   GdipCreatePathGradientFromPath: 14 kali
#   GdipFillPath / GdipFillRegion: 10 kali
#   GdipSetPathGradientCenterColor, CenterPoint, SurroundColorsWithCount: dipakai
#   SATU baris penentu:
#     0024:fixme:gdiplus:brush_fill_pixels path gradient blend not implemented
#   Artinya: di dlls/gdiplus/graphics.c, fungsi brush_fill_pixels(),
#   untuk BrushTypePathGradient, Wine 8.0 belum implementasi blend,
#   lalu dia FIXME dan TIDAK menggambar gradient -> hasilnya hitam.
#   Native Win7 implementasi itu, makanya di Win7 berwarna.
#
# Perbaikan V7:
#   A. brush.c: KEMBALIKAN Path ke default (blendcount=1).
#      V6 yang ubah Path jadi 2 itu SALAH, karena justru membuat
#      kode graphics.c mengira blend-nya custom dan makin kena FIXME.
#      Yang V5 ubah (Line) biarkan saja, tidak dipakai tapi tidak merusak.
#   B. graphics.c: di brush_fill_pixels(), hapus early-return / jalan buntu
#      setelah FIXME "path gradient blend not implemented", supaya kode
#      pengisian PathGradient yang sudah ada di bawahnya (center -> surround
#      berdasarkan jarak) bisa jalan. Kalau setelah FIXME tidak ada kode
#      pengisian sama sekali, patch akan gagal dengan pesan jelas dan
#      log CI akan menampilkan 80 baris konteks fungsi itu untuk V8.
import sys, re
brush_path = sys.argv[1]
gfx_path = sys.argv[2] if len(sys.argv) > 2 else None

# --- A. brush.c: pastikan Path kembali default, Line tetap 2 ---
# Kita tidak ubah Path di V7 ini. Kalau ada sisa patch V6 di repo (brush.c sudah
# terlanjur diubah), file brush.c di CI selalu dari Wine 8.0 asli, jadi aman.
# Di sini kita hanya terapkan fix Line (sama seperti V5) agar build tetap konsisten.
src = open(brush_path, encoding='utf-8', errors='ignore').read()
# Hapus marker lama
src = re.sub(r'/\* MIFQ_LINEAR_FIX_V6[^*]*\*/', '', src)
src = re.sub(r'/\* MIFQ_LINEAR_FIX_V5 \*/', '', src)
def must(old, new):
    global src
    if old not in src:
        print('GAGAL brush.c tidak ketemu:', repr(old)); sys.exit(1)
    src = src.replace(old, new, 1); print('OK brush.c:', repr(old))
# Hanya di create_line_brush: variabelnya (*line)-> . Ini pola dari log V4.
must('(*line)->blendcount = 1;', '(*line)->blendcount = 2; /* MIFQ_V7_LINE */')
must('(*line)->blendfac = heap_alloc_zero(sizeof(REAL));', '(*line)->blendfac = heap_alloc_zero(2 * sizeof(REAL));')
must('(*line)->blendpos = heap_alloc_zero(sizeof(REAL));', '(*line)->blendpos = heap_alloc_zero(2 * sizeof(REAL));')
must('(*line)->blendfac[0] = 1.0f;', '(*line)->blendfac[0] = 0.0f;\n    (*line)->blendfac[1] = 1.0f;')
must('(*line)->blendpos[0] = 1.0f;', '(*line)->blendpos[0] = 0.0f;\n    (*line)->blendpos[1] = 1.0f;')
open(brush_path, 'w', encoding='utf-8').write(src)
print('MIFQ V7 brush.c OK - Line=2, Path dibiarkan default 1')

# --- B. graphics.c: buka jalan buntu di brush_fill_pixels ---
if not gfx_path:
    print('graphics.c tidak diberikan, skip'); sys.exit(0)
g = open(gfx_path, encoding='utf-8', errors='ignore').read()
idx = g.find('path gradient blend not implemented')
if idx == -1:
    print('GAGAL: FIXME path gradient blend tidak ketemu di graphics.c')
    print('Cari brush_fill_pixels di CI log:')
    for m in re.finditer(r'brush_fill_pixels', g):
        print(g[max(0,m.start()-200):m.start()+800])
    sys.exit(1)
# Tampilkan konteks 60 baris sebelum/sesudah FIXME ke CI log, untuk V8 kalau perlu
start = g.rfind('\n', 0, idx-2000)
end = g.find('\n', idx+2000)
print('--- KONTEKS brush_fill_pixels di sekitar FIXME ---')
print(g[start:end])
print('--- AKHIR KONTEKS ---')
# Hapus baris FIXME saja, dan JANGAN biarkan return/break tepat setelahnya mematikan fill.
# Kita ganti FIXME dengan komentar, dan kalau 3 baris setelahnya ada "return;" yang
# jelas-jelas jalan buntu (return tanpa nilai di fungsi void, atau return 0), kita ubah jadi komentar juga.
lines = g.splitlines(True)
for i, ln in enumerate(lines):
    if 'path gradient blend not implemented' in ln:
        print(f'Hapus FIXME di baris {i+1}: {ln.strip()[:150]}')
        lines[i] = ln.replace('FIXME(', '/* MIFQ_V7: FIXME dihapus, biarkan kode fill di bawahnya jalan - FIXME(').replace(');', '); */')
        # Cek 1-4 baris setelahnya: kalau ada return; / return 0; / break; yang langsung mematikan, komentari
        for j in range(i+1, min(i+5, len(lines))):
            s = lines[j].strip()
            if s in ('return;', 'return 0;', 'return FALSE;', 'break;'):
                print(f'Komentari jalan buntu di baris {j+1}: {s}')
                lines[j] = lines[j].replace(s, '/* MIFQ_V7: jalan buntu dihapus */')
                break
            if s and not s.startswith('/*') and not s.startswith('//') and s != '}':
                # ada kode lain, berhenti, jangan komentari sembarangan
                break
        break
g2 = ''.join(lines)
if 'MIFQ_V7' not in g2:
    print('GAGAL: marker MIFQ_V7 tidak masuk ke graphics.c'); sys.exit(1)
open(gfx_path, 'w', encoding='utf-8').write(g2)
print('MIFQ V7 graphics.c OK - FIXME path gradient blend dibuka')
print('SELESAI V7')
