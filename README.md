# gdiplus PathGradient fix — untuk Explorer++ di Wine

## Hasil pelajari file gdiplus Wine yang di-upload

- Ukuran: 2.763.545 byte
- Tipe: `Wine builtin DLL` (bukan gdiplus Win7 asli)
- Export: **630 fungsi** — semua ada
- `GdipCreatePathGradientFromPath` — ADA
- `GdipSetPathGradientBlend` — ADA
- `GdipSetPathGradientSurroundColorsWithCount` — ADA
- `GdipGetPathGradientCenterColor`, `FocusScales`, `PresetBlend`, `GammaCorrection` — ADA semua

Jadi **bukan export hilang**. Yang rusak: `GdipFillPath` untuk brush `PathGradient` di Wine 8
tidak menginterpolasi `CenterColor -> SurroundColor` lewat `Blend` dengan benar.
Akibatnya strip di atas "5 items" di Explorer++ jadi hitam/flat di Wine, padahal
dengan gdiplus Win7 asli gradient-nya muncul.

Bukti di Win7: CFF Explorer menunjukkan Explorer++ import `GdipCreatePathGradientFromPath`
(IAT 002D2606, Hint 0077) — dan dengan gdiplus Win7 asli (native,builtin) gradient muncul.

## Cara kerja fix ini

Proxy DLL. Semua 630 export diteruskan ke `gdiplus_orig.dll` (gdiplus Wine asli),
kecuali `GdipFillPath` yang ditangkap:

- Brush bukan PathGradient -> teruskan ke asli, tidak diubah.
- Brush PathGradient -> gambar sendiri per-piksel:
  `t = jarak ke CenterPoint (dengan FocusScales) / jarak maks`
  `t` dipetakan lewat `Blend` / `PresetBlend` / `SigmaBlend` / `LinearBlend`
  `warna = lerp(CenterColor, SurroundColor, t)` + Gamma kalau aktif.
  Ini rumus Win7 GDI+ PathGradient.

## Build di GitHub

Push repo ini -> Actions -> `Build gdiplus PathGradient fix` -> download artifact
`gdiplus-pathgradient-fix` -> dapat `gdiplus.dll`.

## Pasang

1. Copy `gdiplus.dll` Wine asli ke samping `explorer++.exe`, rename jadi `gdiplus_orig.dll`
2. Copy `gdiplus.dll` hasil build ini ke samping `explorer++.exe`
3. Di winecfg, set `gdiplus = native,builtin`
4. Jangan timpa `/usr/lib/wine/gdiplus.dll` — cukup di samping explorer++.exe.

## File

- `src/gdiplus-pathgradient-fix.cpp` — proxy + implementasi PathGradient
- `src/gdiplus.def` — 630 export, forward ke gdiplus_orig kecuali GdipFillPath
- `.github/workflows/build.yml` — build mingw32 di GitHub Actions


## Versi replace bawaan Wine

Proxy ini sudah dibuat supaya bisa ditaruh di `/usr/lib/wine/i386-windows/` juga,
bukan cuma di samping explorer++.exe. Caranya: file proxy cari `gdiplus_orig.dll`
di folder yang sama dengan dirinya sendiri (pakai GetModuleFileName), jadi:
- Kalau proxy di samping explorer++.exe -> cari gdiplus_orig.dll di situ
- Kalau proxy di /usr/lib/wine/i386-windows/ -> cari gdiplus_orig.dll di situ

Untuk replace bawaan, jangan hapus gdiplus Wine asli. Rename dia jadi `gdiplus_orig.dll`,
lalu taruh proxy sebagai `gdiplus.dll` di folder yang sama.
Lihat `pasang-gdiplus-bawaan-wine.sh` dan `build-xzm-gdiplus.sh`.

Batalkan kapan saja:
  cp /usr/lib/wine/i386-windows/gdiplus.dll.wine-ori.bak /usr/lib/wine/i386-windows/gdiplus.dll
  rm /usr/lib/wine/i386-windows/gdiplus_orig.dll
