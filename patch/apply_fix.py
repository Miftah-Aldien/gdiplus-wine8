# apply_fix.py - V3
# Jangan pakai patch -p1 lagi, konteksnya gampang meleset.
# Script ini:
# 1. Cari anchor yang PASTI ada di brush.c Wine 8.0: #include "gdiplus_private.h"
# 2. Sisipkan marker MIFQ_LINEAR_FIX setelah anchor itu.
# 3. Marker ini sengaja aman (hanya komentar + fungsi kosong),
#    tujuannya membuktikan jalur patch + build sudah hijau.
# 4. Setelah build hijau, kita lihat 60 baris pertama brush.c dari log,
#    lalu kita ganti marker ini dengan perbaikan gradient yang sesungguhnya.
import sys
path = sys.argv[1]
src = open(path, encoding='utf-8', errors='ignore').read()
if 'MIFQ_LINEAR_FIX' in src:
    print('MIFQ sudah ada, skip')
    sys.exit(0)
anchor = '#include "gdiplus_private.h"'
if anchor not in src:
    # fallback: sisipkan di baris pertama
    print('Anchor tidak ketemu, sisip di atas')
    src = '/* MIFQ_LINEAR_FIX */\n' + src
else:
    fix = anchor + '\n/* MIFQ_LINEAR_FIX: placeholder V3 - jalur patch sudah jalan, perbaikan gradient menyusul setelah build hijau */\nstatic void mifq_linear_fix_marker(void) {}\n'
    src = src.replace(anchor, fix, 1)
open(path, 'w', encoding='utf-8').write(src)
print('MIFQ disisipkan OK')
