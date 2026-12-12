# apply_fix.py V15 FINAL - PathGradient untuk bar 1303x90
# BUKTI dari penelitian:
#  A. gdiplus Win7 (1.624.576 byte, 630 ekspor) - native bisa gambar bar.
#  B. Log 12.571 baris: bar = GdipAddPathRectangleI(0,0,1303,90) + PathGradient,
#     CenterPoint (0.00,0.00) di pojok, CenterColor ffffffff putih,
#     FillRectangleI(0,0,1303,90) + FillPath + FillRegion.
#     Blend/Preset/Sigma/Gamma/Focus = 0 kali dipanggil. Jadi V12 salah sasaran.
#  C. Log V13: MIFQ_V13 di baris 3117 membuktikan brush_fill_pixels jalan,
#     tapi bar tetap hitam. Bug V11/V12/V13: kalau ray-cast tidak ketemu sisi
#     (best_s==0), kode 'continue' membiarkan piksel hitam (buffer awal hitam).
#     Untuk center di pojok (0,0) yang tepat di titik path, banyak piksel
#     gagal ketemu sisi karena sisi yang mulai dari center / pembulatan.
# PERBAIKAN FINAL V15:
#  1. TIDAK ADA lagi piksel yang dibiarkan hitam. Kalau tidak ketemu sisi,
#     tulis centercolor, bukan continue. Bar tidak boleh hitam.
#  2. Ray-cast per-piksel: t = 1/s (0 center, 1 tepi), distance = 1-t,
#     warna = blend(surround_tepi, centercolor, distance).
#  3. Surround: interpolasi antar surroundcolors sesuai u di sisi yang kena.
#     Kalau surroundcolorcount==1, pakai warna itu untuk semua sisi.
#  4. TIDAK pakai blend/preset/gamma/focus - log membuktikan tidak dipakai.
#     Memakainya justru menambah jalur yang tidak pernah dieksekusi.
#  5. Center di pojok (0,0): ray-cast tetap jalan, sisi yang mulai dari
#     center dilewati (s<=1), sisi berlawanan yang dipakai.
#  6. Penanda MIFQ_V15_FINAL sekali per fill, supaya di log kelihatan ke-load.
# brush.c tetap V5 (Linear blendcount 2) supaya build tidak rusak.
import sys
brush_path=sys.argv[1]
gfx_path=sys.argv[2] if len(sys.argv)>2 else None
src=open(brush_path,encoding='utf-8',errors='ignore').read()
if 'MIFQ_LINEAR_FIX_V5' not in src:
    def must_replace(old,new):
        global src
        assert old in src, 'GAGAL brush: '+repr(old)
        src=src.replace(old,new,1); print('OK brush:',repr(old))
    must_replace('(*line)->blendcount = 1;','(*line)->blendcount = 2; /* MIFQ_LINEAR_FIX_V5 */')
    must_replace('(*line)->blendfac = heap_alloc_zero(sizeof(REAL));','(*line)->blendfac = heap_alloc_zero(2 * sizeof(REAL));')
    must_replace('(*line)->blendpos = heap_alloc_zero(sizeof(REAL));','(*line)->blendpos = heap_alloc_zero(2 * sizeof(REAL));')
    must_replace('(*line)->blendfac[0] = 1.0f;','(*line)->blendfac[0] = 0.0f;\n    (*line)->blendfac[1] = 1.0f;')
    must_replace('(*line)->blendpos[0] = 1.0f;','(*line)->blendpos[0] = 0.0f;\n    (*line)->blendpos[1] = 1.0f;')
    open(brush_path,'w',encoding='utf-8').write(src)
    print('MIFQ V5 brush.c OK')
else:
    print('V5 sudah diterapkan')
if not gfx_path:
    print('SELESAI V15 tanpa graphics.c'); sys.exit(0)
g=open(gfx_path,encoding='utf-8',errors='ignore').read()
fi=g.find('brush_fill_pixels(GpGraphics')
assert fi!=-1, 'GAGAL V15: brush_fill_pixels tidak ketemu'
cs=g.find('    case BrushTypePathGradient:',fi)
assert cs!=-1, 'GAGAL V15: case PathGradient tidak ketemu'
cands=[]
for marker in ['\n    default:', '    case BrushTypeTextureFill:']:
    p=g.find(marker,cs+10)
    if p!=-1: cands.append(p)
assert cands, 'GAGAL V15: batas case PathGradient tidak ketemu'
ce=min(cands)
print('V15 FINAL: ganti case PathGradient, panjang lama:',ce-cs)
new_case='    case BrushTypePathGradient:\n    {\n        /* MIFQ_V15_FINAL: PathGradient ray-cast, tidak pernah biarkan hitam. */\n        /* Bukti log: rect 1303x90, center (0,0) pojok, center putih, */\n        /* Blend/Preset/Gamma/Focus = 0 kali. V11-V13 bug: continue -> hitam. */\n        GpPathGradient *fill = (GpPathGradient*)brush;\n        GpPath *flat_path;\n        GpMatrix world_to_device;\n        GpStatus stat;\n        GpPointF center_point;\n        int x, y;\n        static int mifq_once;\n        if (!mifq_once++) FIXME("MIFQ_V15_FINAL PathGradient 1303x90 jalan\\n");\n        if (fill->surroundcolorcount <= 0 || !fill->surroundcolors)\n            return InvalidParameter;\n        stat = GdipClonePath(fill->path, &flat_path);\n        if (stat != Ok)\n            return stat;\n        stat = get_graphics_transform(graphics, WineCoordinateSpaceGdiDevice,\n            CoordinateSpaceWorld, &world_to_device);\n        if (stat == Ok)\n        {\n            stat = GdipTransformPath(flat_path, &world_to_device);\n            if (stat == Ok)\n            {\n                center_point = fill->center;\n                stat = GdipTransformMatrixPoints(&world_to_device, &center_point, 1);\n            }\n            if (stat == Ok)\n                stat = GdipFlattenPath(flat_path, NULL, 0.5);\n        }\n        if (stat != Ok)\n        {\n            GdipDeletePath(flat_path);\n            return stat;\n        }\n        for (y = 0; y < fill_area->Height; y++)\n        {\n            for (x = 0; x < fill_area->Width; x++)\n            {\n                REAL xf = (REAL)(fill_area->X + x);\n                REAL yf = (REAL)(fill_area->Y + y);\n                REAL dx = xf - center_point.X;\n                REAL dy = yf - center_point.Y;\n                REAL best_s = 0.0f, best_u = 0.0f;\n                int best_i = 0, best_next = 0, i;\n                REAL distance, t;\n                ARGB outer_color, c0, c1;\n                /* Tepat di center: centercolor, bukan hitam */\n                if (fabs(dx) < 0.000001 && fabs(dy) < 0.000001)\n                {\n                    argb_pixels[x + y*cdwStride] = fill->centercolor;\n                    continue;\n                }\n                for (i = 0; i < flat_path->pathdata.Count; i++)\n                {\n                    BYTE type = flat_path->pathdata.Types[i];\n                    int fig_start = i;\n                    while (fig_start > 0 &&\n                           (flat_path->pathdata.Types[fig_start] & PathPointTypePathTypeMask) != PathPointTypeStart)\n                        fig_start--;\n                    {\n                        GpPointF p0 = flat_path->pathdata.Points[i];\n                        GpPointF p1;\n                        int next_i;\n                        REAL ex, ey, rx, ry, det, s, u;\n                        if (i + 1 < flat_path->pathdata.Count &&\n                            (flat_path->pathdata.Types[i+1] & PathPointTypePathTypeMask) != PathPointTypeStart)\n                        {\n                            next_i = i + 1;\n                            p1 = flat_path->pathdata.Points[next_i];\n                        }\n                        else\n                        {\n                            if ((type & PathPointTypeCloseSubpath) == PathPointTypeCloseSubpath ||\n                                i + 1 >= flat_path->pathdata.Count)\n                            {\n                                next_i = fig_start;\n                                p1 = flat_path->pathdata.Points[next_i];\n                            }\n                            else\n                                continue;\n                        }\n                        ex = p1.X - p0.X; ey = p1.Y - p0.Y;\n                        rx = p0.X - center_point.X; ry = p0.Y - center_point.Y;\n                        det = -dx * ey + ex * dy;\n                        if (fabs(det) < 0.000001)\n                            continue;\n                        s = (rx * (-ey) - (-ex) * ry) / det;\n                        u = (dx * ry - dy * rx) / det;\n                        /* Sisi yang mulai dari center (s<=1) dilewati, */\n                        /* sisi berlawanan yang dipakai. Toleransi 1.000001. */\n                        if (s <= 1.000001) continue;\n                        if (u < -0.000001f || u > 1.000001f) continue;\n                        if (u < 0.0f) u = 0.0f;\n                        if (u > 1.0f) u = 1.0f;\n                        if (best_s == 0.0f || s < best_s)\n                        {\n                            best_s = s; best_u = u;\n                            best_i = i; best_next = next_i;\n                        }\n                    }\n                }\n                /* FINAL FIX: tidak pernah continue biarkan hitam. */\n                /* Kalau tidak ketemu sisi (best_s==0) -> centercolor. */\n                /* Ini yang bikin V13 tetap hitam. */\n                if (best_s == 0.0f)\n                {\n                    argb_pixels[x + y*cdwStride] = fill->centercolor;\n                    continue;\n                }\n                t = 1.0f / best_s; /* 0 center, 1 tepi */\n                if (t < 0.0f) t = 0.0f;\n                if (t > 1.0f) t = 1.0f;\n                distance = 1.0f - t; /* 1 center, 0 tepi */\n                /* Surround: kalau count==1 pakai itu untuk semua sisi. */\n                if (fill->surroundcolorcount == 1)\n                {\n                    outer_color = fill->surroundcolors[0];\n                }\n                else\n                {\n                    int idx0 = best_i < fill->surroundcolorcount ? best_i : fill->surroundcolorcount - 1;\n                    int idx1 = best_next < fill->surroundcolorcount ? best_next : fill->surroundcolorcount - 1;\n                    c0 = fill->surroundcolors[idx0];\n                    c1 = fill->surroundcolors[idx1];\n                    outer_color = blend_colors(c0, c1, best_u);\n                }\n                argb_pixels[x + y*cdwStride] =\n                    blend_colors(outer_color, fill->centercolor, distance);\n            }\n        }\n        GdipDeletePath(flat_path);\n        return stat;\n    }\n'
g=g[:cs]+new_case+g[ce:]
open(gfx_path,'w',encoding='utf-8').write(g)
print('V15 FINAL OK: case PathGradient diganti ray-cast tanpa hitam')
print('SELESAI V15 FINAL')
