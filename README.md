V7 - DARI LOG, BUKAN TEBAKAN

Log /tmp/gdiplus.log (3046 baris) yang kamu kirim, hasil saring:
- GdipCreateLineBrush: 0 kali
  -> V5 salah sasaran. Linear tidak dipakai sama sekali.
- GdipCreatePathGradientFromPath: 14 kali
- GdipFillPath / GdipFillRegion: 10 kali
- GdipSetPathGradientCenterColor / CenterPoint / SurroundColorsWithCount: dipakai
- Satu baris penentu:
    fixme:gdiplus:brush_fill_pixels path gradient blend not implemented

Artinya di Wine 8.0, dlls/gdiplus/graphics.c, fungsi brush_fill_pixels(),
untuk PathGradient, Wine belum implementasi blend, lalu berhenti -> hitam.
Di Win7 native, fungsi itu diimplementasi, makanya berwarna.

V7:
A. brush.c: Path DIKEMBALIKAN ke default (blendcount=1).
   V6 yang ubah Path jadi 2 itu salah, justru bikin makin kena FIXME.
   Line tetap 2 seperti V5 (tidak dipakai, tapi tidak merusak).
B. graphics.c: hapus FIXME + jalan buntu (return/break) setelahnya di
   brush_fill_pixels, supaya kode pengisian PathGradient yang sudah ada
   di bawahnya (center -> surround) bisa jalan.
   Patch juga mencetak 60 baris konteks fungsi itu ke CI log, jadi
   kalau ternyata di bawah FIXME tidak ada kode pengisian sama sekali,
   V8 bisa ditulis tepat dari log itu, bukan tebak lagi.

Cara update:
1. Timpa build.yml + apply_fix.py V7 (JANGAN pakai V6)
2. Commit, tunggu hijau, download Artifacts
3. Replace lagi dengan cara yang sudah aman (builtin, bukan native)
4. Tes Display Window Colors + status bar Explorer++

Tes yang menentukan:
- Kalau sudah berwarna -> selesai, tinggal tanam + XZM
- Kalau masih hitam, kirim CI log bagian "KONTEKS brush_fill_pixels" -
  dari situ V8 akan implementasi pengisian PathGradient-nya langsung.
