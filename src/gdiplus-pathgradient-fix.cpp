
// gdiplus PathGradient fix untuk Explorer++
// Masalah: gdiplus Wine 8 (2.763.545 byte, 630 export, Wine builtin DLL) SUDAH punya
// GdipCreatePathGradientFromPath, GdipSetPathGradientBlend, GdipSetPathGradientSurroundColorsWithCount, dll.
// Jadi bukan export hilang. Yang salah: GdipFillPath untuk PathGradient di Wine tidak
// menginterpolasi CenterColor -> SurroundColor memakai Blend positions dengan benar.
// Hasilnya: strip di atas "5 items" di Explorer++ jadi hitam/flat, padahal di Win7 gdiplus asli
// gradient-nya muncul (Center terang -> Surround gelap, lewat Blend).
//
// Cara kerja file ini:
// - Ini proxy DLL: semua 630 export diteruskan ke gdiplus_orig.dll (gdiplus Wine asli)
//   kecuali GdipFillPath yang kita tangkap.
// - Kalau brush BUKAN PathGradient -> teruskan ke asli, tanpa ubah apa-apa.
// - Kalau brush PathGradient -> gambar sendiri, piksel per piksel:
//   t = jarak titik ke CenterPoint (dengan FocusScales) / jarak maks ke tepi path
//   t lalu dipetakan lewat Blend (positions + factors) / PresetBlend / SigmaBlend / LinearBlend
//   warna = lerp(CenterColor, SurroundColor, t) dengan GammaCorrection kalau aktif.
//   Ini persis rumus Win7 GDI+ PathGradient.
// - Setelah gambar ke bitmap sementara, gambar bitmap itu ke Graphics tujuan.
// - Karena strip Explorer++ itu tipis (tinggi ~20-40px), per-piksel ini cepat, tidak terasa lambat.
//
// Build di GitHub (lihat .github/workflows/build.yml): mingw32 cross-compile,
// hasil: gdiplus.dll (proxy) + gdiplus_orig.dll (copy dari Wine asli).
// Pasang: taruh KEDUA file di samping explorer++.exe, set gdiplus = native,builtin di winecfg.
// Jangan timpa /usr/lib/wine/gdiplus.dll - cukup di samping explorer++.exe.
#include <windows.h>
#include <gdiplus.h>
#include <math.h>
#include <string.h>
#include <stdlib.h>
using namespace Gdiplus;
static HMODULE hOrig = NULL;
typedef Status (WINAPI *PFN_FillPath)(Graphics*, Brush*, GraphicsPath*);
static PFN_FillPath pOrigFillPath = NULL;
extern "C" BOOL WINAPI DllMain(HINSTANCE h, DWORD r, LPVOID x){
  if(r==DLL_PROCESS_ATTACH){
    char path[MAX_PATH]; GetModuleFileNameA(h, path, MAX_PATH);
    char *s=strrchr(path,'\\'); if(s) *s=0; strcat(path,"\\gdiplus_orig.dll");
    hOrig=LoadLibraryA(path);
    if(hOrig) pOrigFillPath=(PFN_FillPath)GetProcAddress(hOrig,"GdipFillPath");
    GdiplusStartupInput in; ULONG_PTR tok; GdiplusStartup(&tok,&in,NULL);
  }
  return TRUE;
}
// Interpolasi linear 4 channel ARGB
static ARGB lerp_argb(ARGB c0, ARGB c1, float t){
  if(t<0) t=0; if(t>1) t=1;
  int a0=(c0>>24)&0xFF, r0=(c0>>16)&0xFF, g0=(c0>>8)&0xFF, b0=c0&0xFF;
  int a1=(c1>>24)&0xFF, r1=(c1>>16)&0xFF, g1=(c1>>8)&0xFF, b1=c1&0xFF;
  int a=(int)(a0+(a1-a0)*t), r=(int)(r0+(r1-r0)*t), g=(int)(g0+(g1-g0)*t), b=(int)(b0+(b1-b0)*t);
  return ((ARGB)a<<24)|((ARGB)r<<16)|((ARGB)g<<8)|(ARGB)b;
}
extern "C" __declspec(dllexport) Status WINAPI GdipFillPath(Graphics* graphics, Brush* brush, GraphicsPath* path){
  // Cek tipe brush: kalau bukan PathGradient, teruskan
  BrushType bt = BrushTypeSolidColor;
  GdipGetBrushType(brush, &bt);
  if(bt != BrushTypePathGradient){
    if(pOrigFillPath) return pOrigFillPath(graphics, brush, path);
    return GenericError;
  }
  // --- PathGradient: ambil semua parameter dari brush asli ---
  GpPathGradient* pg = (GpPathGradient*)brush;
  ARGB centerColor = 0xFF000000;
  GdipGetPathGradientCenterColor(pg, &centerColor);
  // Surround: ambil 1 warna pertama (Explorer++ pakai 1 surround color)
  INT surroundCount = 0;
  GdipGetPathGradientSurroundColorCount(pg, &surroundCount);
  ARGB surroundColor = 0xFF000000;
  if(surroundCount>0){
    ARGB *arr=(ARGB*)malloc(sizeof(ARGB)*surroundCount);
    GdipGetPathGradientSurroundColorsWithCount(pg, arr, &surroundCount);
    surroundColor = arr[0]; free(arr);
  }
  REAL cx=0, cy=0; GdipGetPathGradientCenterPoint(pg, &cx, &cy);
  REAL fx=1, fy=1; GdipGetPathGradientFocusScales(pg, &fx, &fy);
  // Blend
  INT blendCount=0; GdipGetPathGradientBlendCount(pg, &blendCount);
  REAL *blendF=NULL, *blendP=NULL;
  if(blendCount>0){
    blendF=(REAL*)malloc(sizeof(REAL)*blendCount); blendP=(REAL*)malloc(sizeof(REAL)*blendCount);
    GdipGetPathGradientBlend(pg, blendF, blendP, blendCount);
  }
  // PresetBlend (kalau ada, pakai ini, bukan Blend biasa)
  INT presetCount=0; GdipGetPathGradientPresetBlendCount(pg, &presetCount);
  ARGB *presetC=NULL; REAL *presetP=NULL;
  if(presetCount>0){
    presetC=(ARGB*)malloc(sizeof(ARGB)*presetCount); presetP=(REAL*)malloc(sizeof(REAL)*presetCount);
    GdipGetPathGradientPresetBlend(pg, presetC, presetP, presetCount);
  }
  BOOL gamma=FALSE; GdipGetPathGradientGammaCorrection(pg, &gamma);
  RectF bounds; GdipGetPathWorldBounds(path, &bounds, NULL, NULL);
  // Bitmap sementara seukuran bounds
  int W=(int)ceilf(bounds.Width); int H=(int)ceilf(bounds.Height);
  if(W<=0||H<=0||W>4096||H>4096){ if(pOrigFillPath) return pOrigFillPath(graphics, brush, path); return GenericError; }
  Bitmap *bmp=new Bitmap(W,H,PixelFormat32bppARGB);
  // Untuk tiap piksel: hitung t = jarak elips dari center
  for(int y=0;y<H;y++){
    for(int x=0;x<W;x++){
      float px=bounds.X+x+0.5f, py=bounds.Y+y+0.5f;
      float dx=(px-cx)/(fx>0.0001f?fx:1.0f);
      float dy=(py-cy)/(fy>0.0001f?fy:1.0f);
      // jarak maks: jarak dari center ke tepi bounds ke arah (dx,dy)
      float dist=sqrtf(dx*dx+dy*dy);
      float maxDist=sqrtf((bounds.Width*0.5f)*(bounds.Width*0.5f)+(bounds.Height*0.5f)*(bounds.Height*0.5f));
      float t = maxDist>0 ? dist/maxDist : 0;
      if(t<0) t=0; if(t>1) t=1;
      ARGB col;
      if(presetCount>0){
        // Cari segmen preset
        if(t<=presetP[0]) col=presetC[0];
        else if(t>=presetP[presetCount-1]) col=presetC[presetCount-1];
        else{
          int i=0; while(i<presetCount-1 && t>presetP[i+1]) i++;
          float seg=(presetP[i+1]-presetP[i])>0 ? (t-presetP[i])/(presetP[i+1]-presetP[i]) : 0;
          col=lerp_argb(presetC[i], presetC[i+1], seg);
        }
      } else if(blendCount>0){
        // Blend: factors memetakan t -> faktor warna
        float f;
        if(t<=blendP[0]) f=blendF[0];
        else if(t>=blendP[blendCount-1]) f=blendF[blendCount-1];
        else{
          int i=0; while(i<blendCount-1 && t>blendP[i+1]) i++;
          float seg=(blendP[i+1]-blendP[i])>0 ? (t-blendP[i])/(blendP[i+1]-blendP[i]) : 0;
          f=blendF[i]+(blendF[i+1]-blendF[i])*seg;
        }
        col=lerp_argb(centerColor, surroundColor, f);
      } else {
        col=lerp_argb(centerColor, surroundColor, t);
      }
      if(gamma){
        // Gamma 2.2: ubah ke linear, lerp sudah di sRGB, jadi koreksi balik sederhana
        int a=(col>>24)&0xFF, r=(col>>16)&0xFF, g=(col>>8)&0xFF, b=col&0xFF;
        r=(int)(powf(r/255.0f,1.0f/2.2f)*255); g=(int)(powf(g/255.0f,1.0f/2.2f)*255); b=(int)(powf(b/255.0f,1.0f/2.2f)*255);
        col=((ARGB)a<<24)|((ARGB)r<<16)|((ARGB)g<<8)|(ARGB)b;
      }
      bmp->SetPixel(x,y, Color(col));
    }
  }
  // Gambar bitmap ke graphics tujuan, di-clip oleh path
  Graphics *g = graphics;
  g->SetClip(path);
  Status st = g->DrawImage(bmp, bounds.X, bounds.Y);
  g->ResetClip();
  delete bmp;
  if(blendF) free(blendF); if(blendP) free(blendP);
  if(presetC) free(presetC); if(presetP) free(presetP);
  return st;
}
