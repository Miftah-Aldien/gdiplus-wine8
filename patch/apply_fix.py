# apply_fix.py V11 - LANGSUNG KE INTI, SATU BUILD, TANPA TAMBAL BOLAK-BALIK
# Masalah: case PathGradient di brush_fill_pixels Wine 8.0 memakai
#  raster segitiga center-start-end + 2 pembagian (center_distance dan
#  dy*pdx-dx*pdy). Kedua penyebut bisa 0, jarak bisa di luar [0,1],
#  segitiga degenerat menimpa pixel benar dengan hitam. V9/V10 hanya
#  menambal pembagian itu satu-satu, jadi tetap hitam.
# Solusi V11: GANTI TOTAL isi case PathGradient dengan algoritma
#  yang sama seperti native Win7 (dan yang dipakai Explorer++):
#  untuk SETIAP pixel di fill_area:
#   1. vektor d = pixel - center. Kalau pixel == center -> centercolor.
#   2. Sinar center + s*d, cari tabrakan PERTAMA (s > 1 terkecil)
#      dengan SETIAP segmen garis path yang sudah di-flatten.
#      Tidak ada tabrakan -> pixel di luar path -> JANGAN TULIS.
#   3. t = 1/s = jarak center-pixel / jarak center-tepi (0 di center,
#      1 di tepi). distance = 1 - t (1 di center, 0 di tepi).
#   4. outer = warna surround di titik tabrakan (interpolasi
#      surround[start] -> surround[end] pakai parameter u segmen).
#   5. pixel = blend_colors(outer, centercolor, distance).
# Tidak ada lagi: center_distance, blend_amount, pembagian yang
# bisa 0, segitiga degenerat, atau pixel di luar segitiga yang
# tertimpa hitam. Satu build, satu ganti total.
# brush.c tetap V5 (LineGradient). get_gdi_brush_color TIDAK diubah.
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
    print('SELESAI V11 tanpa graphics.c'); sys.exit(0)
g = open(gfx_path, encoding='utf-8', errors='ignore').read()
fi = g.find('brush_fill_pixels(GpGraphics')
if fi == -1:
    print('GAGAL V11: brush_fill_pixels tidak ketemu'); sys.exit(1)
case_start = g.find('    case BrushTypePathGradient:', fi)
if case_start == -1:
    print('GAGAL V11: case PathGradient tidak ketemu'); sys.exit(1)
case_end = g.find('\n    default:', case_start)
if case_end == -1:
    print('GAGAL V11: batas default: setelah case PathGradient tidak ketemu'); sys.exit(1)
print('V11: mengganti total case PathGradient, panjang lama:', case_end - case_start)
new_case = '    case BrushTypePathGradient:\n    {\n        /* MIFQ_V11: ganti total - ray-cast per-pixel, bukan segitiga. */\n        GpPathGradient *fill = (GpPathGradient*)brush;\n        GpPath *flat_path;\n        GpMatrix world_to_device;\n        GpStatus stat;\n        GpPointF center_point;\n        int x, y;\n        if (fill->surroundcolorcount <= 0 || !fill->surroundcolors)\n            return InvalidParameter;\n        stat = GdipClonePath(fill->path, &flat_path);\n        if (stat != Ok)\n            return stat;\n        stat = get_graphics_transform(graphics, WineCoordinateSpaceGdiDevice,\n            CoordinateSpaceWorld, &world_to_device);\n        if (stat == Ok)\n        {\n            stat = GdipTransformPath(flat_path, &world_to_device);\n            if (stat == Ok)\n            {\n                center_point = fill->center;\n                stat = GdipTransformMatrixPoints(&world_to_device, &center_point, 1);\n            }\n            if (stat == Ok)\n                stat = GdipFlattenPath(flat_path, NULL, 0.5);\n        }\n        if (stat != Ok)\n        {\n            GdipDeletePath(flat_path);\n            return stat;\n        }\n        for (y = 0; y < fill_area->Height; y++)\n        {\n            for (x = 0; x < fill_area->Width; x++)\n            {\n                REAL xf = (REAL)(fill_area->X + x);\n                REAL yf = (REAL)(fill_area->Y + y);\n                REAL dx = xf - center_point.X;\n                REAL dy = yf - center_point.Y;\n                REAL best_s = 0.0f;\n                REAL best_u = 0.0f;\n                int best_i = 0, best_next = 0;\n                int i, j;\n                REAL distance, t;\n                ARGB outer_color, c0, c1;\n                if (fabs(dx) < 0.000001 && fabs(dy) < 0.000001)\n                {\n                    argb_pixels[x + y*cdwStride] = fill->centercolor;\n                    continue;\n                }\n                /* Cari tabrakan sinar center + s*d (s > 1 terkecil) */\n                /* dengan setiap segmen flat_path (termasuk segmen penutup). */\n                for (i = 0; i < flat_path->pathdata.Count; i++)\n                {\n                    BYTE type = flat_path->pathdata.Types[i];\n                    int fig_start = i;\n                    /* Cari awal figure: mundur sampai Start */\n                    while (fig_start > 0 &&\n                           (flat_path->pathdata.Types[fig_start] & PathPointTypePathTypeMask) != PathPointTypeStart)\n                        fig_start--;\n                    /* Segmen i -> i+1, atau i -> fig_start kalau penutup/terakhir */\n                    {\n                        GpPointF p0 = flat_path->pathdata.Points[i];\n                        GpPointF p1;\n                        int next_i;\n                        REAL ex, ey, rx, ry, det, s, u;\n                        if (i + 1 < flat_path->pathdata.Count &&\n                            (flat_path->pathdata.Types[i+1] & PathPointTypePathTypeMask) != PathPointTypeStart)\n                        {\n                            next_i = i + 1;\n                            p1 = flat_path->pathdata.Points[next_i];\n                        }\n                        else\n                        {\n                            /* Segmen penutup figure */\n                            if ((type & PathPointTypeCloseSubpath) == PathPointTypeCloseSubpath ||\n                                i + 1 >= flat_path->pathdata.Count)\n                            {\n                                next_i = fig_start;\n                                p1 = flat_path->pathdata.Points[next_i];\n                            }\n                            else\n                                continue;\n                        }\n                        ex = p1.X - p0.X;\n                        ey = p1.Y - p0.Y;\n                        rx = p0.X - center_point.X;\n                        ry = p0.Y - center_point.Y;\n                        /* Selesaikan center + s*d = p0 + u*e */\n                        /* det = dx*(-ey) - (-ex)*dy = -dx*ey + ex*dy */\n                        det = -dx * ey + ex * dy;\n                        if (fabs(det) < 0.000001)\n                            continue; /* sejajar, tidak ada tabrakan tunggal */\n                        s = (rx * (-ey) - (-ex) * ry) / det;\n                        u = (dx * ry - dy * rx) / det;\n                        if (s <= 1.000001)\n                            continue; /* di belakang / di pixel itu sendiri */\n                        if (u < 0.0f || u > 1.0f)\n                            continue; /* di luar segmen */\n                        if (best_s == 0.0f || s < best_s)\n                        {\n                            best_s = s;\n                            best_u = u;\n                            best_i = i;\n                            best_next = next_i;\n                        }\n                    }\n                    (void)j;\n                }\n                if (best_s == 0.0f)\n                    continue; /* di luar path, jangan tulis pixel */\n                t = 1.0f / best_s; /* 0 di center, 1 di tepi */\n                distance = 1.0f - t; /* 1 di center, 0 di tepi */\n                if (distance < 0.0f) distance = 0.0f;\n                if (distance > 1.0f) distance = 1.0f;\n                c0 = fill->surroundcolors[best_i < fill->surroundcolorcount ? best_i : fill->surroundcolorcount - 1];\n                c1 = fill->surroundcolors[best_next < fill->surroundcolorcount ? best_next : fill->surroundcolorcount - 1];\n                outer_color = blend_colors(c0, c1, best_u);\n                argb_pixels[x + y*cdwStride] =\n                    blend_colors(outer_color, fill->centercolor, distance);\n            }\n        }\n        GdipDeletePath(flat_path);\n        return stat;\n    }\n'
g = g[:case_start] + new_case + g[case_end:]
open(gfx_path, 'w', encoding='utf-8').write(g)
print('V11 OK: case PathGradient diganti total (ray-cast)')
print('SELESAI V11')
