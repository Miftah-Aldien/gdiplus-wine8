# gdiplus-gradient FIX V2

Penyebab gagal sebelumnya (dari log):
- build.yml lama compile SEMUA file Wine dlls/gdiplus/*.c
- Header Wine (gdiplusmem.h) butuh macro __WINE_ALLOC_SIZE dll yang tidak ada di MinGW
- Error: expected declaration specifiers before __WINE_ALLOC_SIZE
- Akibatnya semua enum ikut error, build gagal total

Solusi V2:
- TIDAK compile source Wine lagi
- Build DLL minimal mandiri, hanya implementasi LinearGradient yang dibutuhkan Explorer++ + Display Window Colors
- Pakai header MinGW saja, jadi pasti compile
- File: src/gdiplus_minimal.c

Cara pakai:
1. Hapus / ganti file lama di repo dengan file dari zip ini (pertahankan struktur)
2. Commit, Actions akan build lagi
3. Download Artifacts > gdiplus-32bit

Tes:
- Copy gdiplus.dll ke system32, winecfg gdiplus = native, builtin
- Buka Explorer++ > Display Window Colors, preview harus BIRU, bukan hitam
