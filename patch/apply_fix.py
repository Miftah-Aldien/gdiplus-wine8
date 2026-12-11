# apply_fix.py - V4 (sama seperti V3, jalur patch sudah terbukti lolos)
# Anchor: #include "gdiplus_private.h" -> sisip marker MIFQ
# Setelah build hijau, grep di log akan tunjukkan letak fungsi
# GdipCreateLineBrush yang asli, baru V5 pasang perbaikan gradient sesungguhnya.
import sys
path = sys.argv[1]
src = open(path, encoding='utf-8', errors='ignore').read()
if 'MIFQ_LINEAR_FIX' in src:
    print('MIFQ sudah ada, skip')
    sys.exit(0)
anchor = '#include "gdiplus_private.h"'
if anchor not in src:
    src = '/* MIFQ_LINEAR_FIX */\n' + src
else:
    fix = anchor + '\n/* MIFQ_LINEAR_FIX: placeholder V4 - jalur patch sudah jalan, perbaikan gradient menyusul setelah build hijau */\nstatic void mifq_linear_fix_marker(void) {}\n'
    src = src.replace(anchor, fix, 1)
open(path, 'w', encoding='utf-8').write(src)
print('MIFQ disisipkan OK')
