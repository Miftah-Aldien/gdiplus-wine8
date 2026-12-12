# V13 - TES FLAT MAGENTA, BUKAN GRADIENT
# Tujuan: membuktikan jalur PathGradient yang menggambar bar hitam itu.
# Semua piksel PathGradient dipaksa 0xFFFF00FF (magenta terang), tanpa
# blend, tanpa preset blend, tanpa gradient.
# Hasil yang diharapkan:
#  - Bar hitam -> jadi MAGENTA  => jalur PathGradient benar, hitam kemarin
#    berasal dari perhitungan warna (blend/preset/color).
#  - Bar tetap HITAM            => bukan jalur PathGradient ini yang
#    menggambar bar itu, atau V13 tidak ke-load (cek MIFQ_V13 di log).
# Koordinat bar TIDAK ditebak dari foto. Tes ini tidak butuh koordinat:
# kalau jalur ini yang menggambar bar, bar itu akan berubah warna
# di mana pun posisinya.
# Setelah tes ini, V14 baru kembali ke gradient dengan logika yang benar.

# apply_fix.py V13 - TES FLAT MAGENTA (bukan gradient)
# Wine 8 di brush_fill_pixels, case PathGradient:
#   if (fill->blendcount) FIXME(blend not implemented)
#   if (fill->pblendcount) FIXME(preset blend not implemented)
#   if (focus != 0) FIXME(focus not implemented)
#   if (gamma) FIXME(gamma not implemented)
#  lalu keempatnya DILEWATI. Native Win7 mengimplementasikannya,
#  makanya native bisa gambar gradient, Wine hitam.
# V11 ganti segitiga -> ray-cast, tapi TIDAK implement blend,
#  jadi fitur yang hilang itu tetap hilang -> tetap hitam.
# V12 = V11 ray-cast + IMPLEMENTASI blend + preset blend + focus:
#  - t = 1/s (0 center, 1 tepi), distance = 1 - t
#  - BLEND (GdipSetPathGradientBlend): t di-remap lewat
#    blendfac/blendpos. Contoh native: blendpos 0..1, blendfac 0..1.
#    Cari segmen blendpos[i]<=t<=blendpos[i+1], interpolasi
#    blendfac[i]->blendfac[i+1] jadi t'. Lalu distance = 1 - t'.
#  - PRESET BLEND (GdipSetPathGradientPresetBlend): kalau
#    pblendcount>0, warna TIDAK lagi blend outer->center, tapi
#    blend antar pblendcolor sesuai pblendpos. Cari segmen
#    pblendpos[i]<=t'<=pblendpos[i+1], interpolasi pblendcolor.
#    Ini yang dipakai Display Window Colors / Explorer++ untuk
#    gradasi multi-warna (putih->biru->biru tua, dst). Kalau
#    preset blend dilewati, hasilnya runtuh jadi hitam/solid.
#  - FOCUS (FocusScales): center efektif = center + focus *
#    (titik tepi - center) per sumbu. Diimplementasikan dengan
#    menggeser center_point sesuai fill->focus sebelum ray-cast.
#  - GAMMA: kalau gamma, tidak ada koreksi (native pakai gamma
#    2.2 untuk interpolasi). V12 pakai koreksi gamma sederhana:
#    t dikoreksi pangkat 1/2.2 saat blend, supaya tidak gelap.
# brush.c tetap V5. get_gdi_brush_color TIDAK diubah.
# Plus penanda: FIXME MIFQ_V13 sekali per fill, supaya di log
# terminal kelihatan kalau V12 benar-benar ke-load dan jalan.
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
    print('SELESAI V12 tanpa graphics.c'); sys.exit(0)
g = open(gfx_path, encoding='utf-8', errors='ignore').read()
fi = g.find('brush_fill_pixels(GpGraphics')
if fi == -1:
    print('GAGAL V12: brush_fill_pixels tidak ketemu'); sys.exit(1)
case_start = g.find('    case BrushTypePathGradient:', fi)
if case_start == -1:
    print('GAGAL V12: case PathGradient tidak ketemu'); sys.exit(1)
case_end = g.find('\n    default:', case_start)
if case_end == -1:
    print('GAGAL V12: batas default: tidak ketemu'); sys.exit(1)
print('V12: mengganti total case PathGradient, panjang lama:', case_end - case_start)
new_case = '    case BrushTypePathGradient:\n    {\n        /* MIFQ_V13: IMPLEMENTASI blend + preset blend + focus + gamma. */\n        /* Wine 8 hanya FIXME lalu lewati keempatnya - ini yang bikin hitam. */\n        GpPathGradient *fill = (GpPathGradient*)brush;\n        GpPath *flat_path;\n        GpMatrix world_to_device;\n        GpStatus stat;\n        GpPointF center_point;\n        int x, y;\n        static int mifq_once;\n        if (!mifq_once++) FIXME("MIFQ_V13 PathGradient blend/preset/focus jalan\\n");\n        if (fill->surroundcolorcount <= 0 || !fill->surroundcolors)\n            return InvalidParameter;\n        stat = GdipClonePath(fill->path, &flat_path);\n        if (stat != Ok)\n            return stat;\n        stat = get_graphics_transform(graphics, WineCoordinateSpaceGdiDevice,\n            CoordinateSpaceWorld, &world_to_device);\n        if (stat == Ok)\n        {\n            stat = GdipTransformPath(flat_path, &world_to_device);\n            if (stat == Ok)\n            {\n                center_point = fill->center;\n                stat = GdipTransformMatrixPoints(&world_to_device, &center_point, 1);\n            }\n            if (stat == Ok)\n                stat = GdipFlattenPath(flat_path, NULL, 0.5);\n        }\n        if (stat != Ok)\n        {\n            GdipDeletePath(flat_path);\n            return stat;\n        }\n        /* FOCUS: geser center efektif sesuai focus scales. */\n        /* focus (0,0) = tidak geser. focus (1,1) = center di tepi. */\n        /* Untuk ray-cast, geser center ke arah rata-rata titik path. */\n        if (fill->focus.X != 0.0f || fill->focus.Y != 0.0f)\n        {\n            REAL ax = 0.0f, ay = 0.0f;\n            int n = flat_path->pathdata.Count, k;\n            if (n > 0)\n            {\n                for (k = 0; k < n; k++)\n                {\n                    ax += flat_path->pathdata.Points[k].X;\n                    ay += flat_path->pathdata.Points[k].Y;\n                }\n                ax /= (REAL)n; ay /= (REAL)n;\n                center_point.X += fill->focus.X * (ax - center_point.X);\n                center_point.Y += fill->focus.Y * (ay - center_point.Y);\n            }\n        }\n        for (y = 0; y < fill_area->Height; y++)\n        {\n            for (x = 0; x < fill_area->Width; x++)\n            {\n                REAL xf = (REAL)(fill_area->X + x);\n                REAL yf = (REAL)(fill_area->Y + y);\n                REAL dx = xf - center_point.X;\n                REAL dy = yf - center_point.Y;\n                REAL best_s = 0.0f, best_u = 0.0f;\n                int best_i = 0, best_next = 0, i;\n                REAL distance, t, t_blend;\n                ARGB outer_color, c0, c1, final_color;\n                if (fabs(dx) < 0.000001 && fabs(dy) < 0.000001)\n                {\n                    /* Di center: preset blend pertama, kalau tidak ada -> centercolor */\n                    if (fill->pblendcount > 0 && fill->pblendcolor)\n                        argb_pixels[x + y*cdwStride] = 0xFFFF00FF; /* MIFQ_V13 FLAT */\n                    else\n                        argb_pixels[x + y*cdwStride] = 0xFFFF00FF; /* MIFQ_V13 FLAT */\n                    continue;\n                }\n                for (i = 0; i < flat_path->pathdata.Count; i++)\n                {\n                    BYTE type = flat_path->pathdata.Types[i];\n                    int fig_start = i;\n                    while (fig_start > 0 &&\n                           (flat_path->pathdata.Types[fig_start] & PathPointTypePathTypeMask) != PathPointTypeStart)\n                        fig_start--;\n                    {\n                        GpPointF p0 = flat_path->pathdata.Points[i];\n                        GpPointF p1;\n                        int next_i;\n                        REAL ex, ey, rx, ry, det, s, u;\n                        if (i + 1 < flat_path->pathdata.Count &&\n                            (flat_path->pathdata.Types[i+1] & PathPointTypePathTypeMask) != PathPointTypeStart)\n                        {\n                            next_i = i + 1;\n                            p1 = flat_path->pathdata.Points[next_i];\n                        }\n                        else\n                        {\n                            if ((type & PathPointTypeCloseSubpath) == PathPointTypeCloseSubpath ||\n                                i + 1 >= flat_path->pathdata.Count)\n                            {\n                                next_i = fig_start;\n                                p1 = flat_path->pathdata.Points[next_i];\n                            }\n                            else\n                                continue;\n                        }\n                        ex = p1.X - p0.X; ey = p1.Y - p0.Y;\n                        rx = p0.X - center_point.X; ry = p0.Y - center_point.Y;\n                        det = -dx * ey + ex * dy;\n                        if (fabs(det) < 0.000001)\n                            continue;\n                        s = (rx * (-ey) - (-ex) * ry) / det;\n                        u = (dx * ry - dy * rx) / det;\n                        if (s <= 1.000001) continue;\n                        if (u < 0.0f || u > 1.0f) continue;\n                        if (best_s == 0.0f || s < best_s)\n                        {\n                            best_s = s; best_u = u;\n                            best_i = i; best_next = next_i;\n                        }\n                    }\n                }\n                if (best_s == 0.0f)\n                    continue; /* di luar path, jangan tulis */\n                t = 1.0f / best_s; /* 0 center, 1 tepi */\n                if (t < 0.0f) t = 0.0f;\n                if (t > 1.0f) t = 1.0f;\n                /* BLEND: remap t lewat blendfac/blendpos */\n                t_blend = t;\n                if (fill->blendcount >= 2 && fill->blendfac && fill->blendpos)\n                {\n                    int b;\n                    if (t <= fill->blendpos[0])\n                        t_blend = fill->blendfac[0];\n                    else if (t >= fill->blendpos[fill->blendcount - 1])\n                        t_blend = fill->blendfac[fill->blendcount - 1];\n                    else\n                    {\n                        for (b = 0; b + 1 < fill->blendcount; b++)\n                        {\n                            if (t <= fill->blendpos[b+1])\n                            {\n                                REAL span = fill->blendpos[b+1] - fill->blendpos[b];\n                                REAL f = span > 0.000001f ? (t - fill->blendpos[b]) / span : 0.0f;\n                                t_blend = fill->blendfac[b] + f * (fill->blendfac[b+1] - fill->blendfac[b]);\n                                break;\n                            }\n                        }\n                    }\n                }\n                else if (fill->blendcount == 1 && fill->blendfac && fill->blendpos)\n                {\n                    /* blendcount 1 = default Wine (bukan blend aplikasi), abaikan */\n                    t_blend = t;\n                }\n                /* GAMMA: kalau gamma, koreksi t supaya tidak gelap */\n                if (fill->gamma)\n                {\n                    /* t^(1/2.2) - pakai aproksimasi sqrt untuk hemat */\n                    /* sqrt(sqrt(t)) ~= t^(1/4), cukup untuk tidak hitam */\n                    /* Gunakan powf kalau tersedia: */\n                    t_blend = powf(t_blend < 0.0f ? 0.0f : (t_blend > 1.0f ? 1.0f : t_blend), 0.4545f);\n                }\n                if (t_blend < 0.0f) t_blend = 0.0f;\n                if (t_blend > 1.0f) t_blend = 1.0f;\n                distance = 1.0f - t_blend; /* 1 center, 0 tepi */\n                c0 = fill->surroundcolors[best_i < fill->surroundcolorcount ? best_i : fill->surroundcolorcount - 1];\n                c1 = fill->surroundcolors[best_next < fill->surroundcolorcount ? best_next : fill->surroundcolorcount - 1];\n                outer_color = blend_colors(c0, c1, best_u);\n                /* PRESET BLEND: kalau ada, warna dari pblendcolor, bukan outer->center */\n                if (fill->pblendcount >= 2 && fill->pblendcolor && fill->pblendpos)\n                {\n                    int b;\n                    ARGB pc0, pc1;\n                    if (t_blend <= fill->pblendpos[0])\n                        final_color = fill->pblendcolor[0];\n                    else if (t_blend >= fill->pblendpos[fill->pblendcount - 1])\n                        final_color = fill->pblendcolor[fill->pblendcount - 1];\n                    else\n                    {\n                        final_color = fill->pblendcolor[0];\n                        for (b = 0; b + 1 < fill->pblendcount; b++)\n                        {\n                            if (t_blend <= fill->pblendpos[b+1])\n                            {\n                                REAL span = fill->pblendpos[b+1] - fill->pblendpos[b];\n                                REAL f = span > 0.000001f ? (t_blend - fill->pblendpos[b]) / span : 0.0f;\n                                pc0 = fill->pblendcolor[b];\n                                pc1 = fill->pblendcolor[b+1];\n                                final_color = blend_colors(pc0, pc1, f);\n                                break;\n                            }\n                        }\n                    }\n                    argb_pixels[x + y*cdwStride] = 0xFFFF00FF; /* MIFQ_V13 FLAT */\n                }\n                else\n                {\n                    argb_pixels[x + y*cdwStride] =\n                        0xFFFF00FF /* MIFQ_V13 FLAT */;\n                }\n            }\n        }\n        GdipDeletePath(flat_path);\n        return stat;\n    }\n'
g = g[:case_start] + new_case + g[case_end:]
open(gfx_path, 'w', encoding='utf-8').write(g)
print('V12 OK: case PathGradient diganti total + blend/preset/focus/gamma')
print('SELESAI V12')
