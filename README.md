# gdiplus-gradient

Fork gdiplus Wine 8, fokus perbaikan LinearGradient untuk Explorer++.

Source asli: Wine 8.0 dlls/gdiplus

## Cara pakai di GitHub (tanpa download di Porteus)
1. Buat repo baru `gdiplus-gradient` (kosong)
2. Upload semua file dari zip ini ke repo, pertahankan struktur folder
3. Buka tab Actions > build gdiplus 32-bit
4. Download Artifacts > gdiplus-32bit

## Pasang di Wine
1. Copy gdiplus.dll ke system32 prefix, contoh:
   /tmp/test/drive_c/windows/system32/
2. winecfg > Libraries > gdiplus = native, builtin
3. Jalankan explorer++.exe
4. Tes di dialog Display Window Colors, preview harus biru, bukan hitam

## Target perbaikan
- GdipCreateLineBrushFromRect
- GdipSetLineBlend / PresetBlend
- FillRectangle LinearGradient
