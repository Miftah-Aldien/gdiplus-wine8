
// gdiplus PathGradient fix v3 — CenterPoint pakai GpPointF* — FIX BUILD ERROR MinGW
// Penyebab error kemarin: di MinGW, fungsi flat Gdip* ada di namespace Gdiplus::DllExports,
// bukan di global. Jadi GdipGetBrushType saja -> "was not declared".
// Fix: semua panggilan flat API pakai Gdiplus::DllExports::Gdip...
// Dan GdipFillPath harus pakai tipe flat (GpGraphics*, GpBrush*, GpPath*), bukan class C++ Graphics*.
// Ini file yang sudah dibetulkan, tinggal push ulang ke GitHub.
#include <windows.h>
#include <gdiplus.h>
#include <math.h>
#include <string.h>
#include <stdlib.h>
using namespace Gdiplus;
namespace DE = Gdiplus::DllExports;
static HMODULE hOrig = NULL;
typedef Status (WINAPI *PFN_FillPath)(GpGraphics*, GpBrush*, GpPath*);
static PFN_FillPath pOrigFillPath = NULL;
extern "C" BOOL WINAPI DllMain(HINSTANCE h, DWORD r, LPVOID x){
  if(r==DLL_PROCESS_ATTACH){
    char path[MAX_PATH]; GetModuleFileNameA(h, path, MAX_PATH);
    char *s=strrchr(path,'\\'); if(s) *s=0; strcat(path,"\\gdiplus_orig.dll");
    hOrig=LoadLibraryA(path);
    if(hOrig) pOrigFillPath=(PFN_FillPath)GetProcAddress(hOrig,"GdipFillPath");
  }
  return TRUE;
}
static ARGB lerp_argb(ARGB c0, ARGB c1, float t){
  if(t<0) t=0; if(t>1) t=1;
  int a0=(c0>>24)&0xFF, r0=(c0>>16)&0xFF, g0=(c0>>8)&0xFF, b0=c0&0xFF;
  int a1=(c1>>24)&0xFF, r1=(c1>>16)&0xFF, g1=(c1>>8)&0xFF, b1=c1&0xFF;
  int a=(int)(a0+(a1-a0)*t), r=(int)(r0+(r1-r0)*t), g=(int)(g0+(g1-g0)*t), b=(int)(b0+(b1-b0)*t);
  return ((ARGB)a<<24)|((ARGB)r<<16)|((ARGB)g<<8)|(ARGB)b;
}
extern "C" __declspec(dllexport) Status WINAPI GdipFillPath(GpGraphics* graphics, GpBrush* brush, GpPath* path){
  GpBrushType bt = BrushTypeSolidColor;
  DE::GdipGetBrushType(brush, &bt);
  if(bt != BrushTypePathGradient){
    if(pOrigFillPath) return pOrigFillPath(graphics, brush, path);
    return GenericError;
  }
  GpPathGradient* pg = (GpPathGradient*)brush;
  ARGB centerColor = 0xFF000000;
  DE::GdipGetPathGradientCenterColor(pg, &centerColor);
  INT surroundCount = 0;
  DE::GdipGetPathGradientSurroundColorCount(pg, &surroundCount);
  ARGB surroundColor = 0xFF000000;
  if(surroundCount>0){
    ARGB *arr=(ARGB*)malloc(sizeof(ARGB)*surroundCount);
    DE::GdipGetPathGradientSurroundColorsWithCount(pg, arr, &surroundCount);
    surroundColor = arr[0]; free(arr);
  }
  GpPointF ptF; DE::GdipGetPathGradientCenterPoint(pg, &ptF);
  REAL cx=ptF.X, cy=ptF.Y;
  REAL fx=1, fy=1; DE::GdipGetPathGradientFocusScales(pg, &fx, &fy);
  INT blendCount=0; DE::GdipGetPathGradientBlendCount(pg, &blendCount);
  REAL *blendF=NULL, *blendP=NULL;
  if(blendCount>0){
    blendF=(REAL*)malloc(sizeof(REAL)*blendCount); blendP=(REAL*)malloc(sizeof(REAL)*blendCount);
    DE::GdipGetPathGradientBlend(pg, blendF, blendP, blendCount);
  }
  INT presetCount=0; DE::GdipGetPathGradientPresetBlendCount(pg, &presetCount);
  ARGB *presetC=NULL; REAL *presetP=NULL;
  if(presetCount>0){
    presetC=(ARGB*)malloc(sizeof(ARGB)*presetCount); presetP=(REAL*)malloc(sizeof(REAL)*presetCount);
    DE::GdipGetPathGradientPresetBlend(pg, presetC, presetP, presetCount);
  }
  BOOL gamma=FALSE; DE::GdipGetPathGradientGammaCorrection(pg, &gamma);
  GpRectF bounds; DE::GdipGetPathWorldBounds(path, &bounds, NULL, NULL);
  int W=(int)ceilf(bounds.Width); int H=(int)ceilf(bounds.Height);
  if(W<=0||H<=0||W>4096||H>4096){ if(pOrigFillPath) return pOrigFillPath(graphics, brush, path); return GenericError; }
  GpBitmap* bmp=NULL;
  DE::GdipCreateBitmapFromScan0(W, H, 0, PixelFormat32bppARGB, NULL, &bmp);
  if(!bmp){ if(pOrigFillPath) return pOrigFillPath(graphics, brush, path); return GenericError; }
  for(int y=0;y<H;y++){
    for(int x=0;x<W;x++){
      float px=bounds.X+x+0.5f, py=bounds.Y+y+0.5f;
      float dx=(px-cx)/(fx>0.0001f?fx:1.0f);
      float dy=(py-cy)/(fy>0.0001f?fy:1.0f);
      float dist=sqrtf(dx*dx+dy*dy);
      float maxDist=sqrtf((bounds.Width*0.5f)*(bounds.Width*0.5f)+(bounds.Height*0.5f)*(bounds.Height*0.5f));
      float t = maxDist>0 ? dist/maxDist : 0;
      if(t<0) t=0; if(t>1) t=1;
      ARGB col;
      if(presetCount>0){
        if(t<=presetP[0]) col=presetC[0];
        else if(t>=presetP[presetCount-1]) col=presetC[presetCount-1];
        else{
          int i=0; while(i<presetCount-1 && t>presetP[i+1]) i++;
          float seg=(presetP[i+1]-presetP[i])>0 ? (t-presetP[i])/(presetP[i+1]-presetP[i]) : 0;
          col=lerp_argb(presetC[i], presetC[i+1], seg);
        }
      } else if(blendCount>0){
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
        int a=(col>>24)&0xFF, r=(col>>16)&0xFF, g=(col>>8)&0xFF, b=col&0xFF;
        r=(int)(powf(r/255.0f,1.0f/2.2f)*255); g=(int)(powf(g/255.0f,1.0f/2.2f)*255); b=(int)(powf(b/255.0f,1.0f/2.2f)*255);
        col=((ARGB)a<<24)|((ARGB)r<<16)|((ARGB)g<<8)|(ARGB)b;
      }
      DE::GdipBitmapSetPixel(bmp, x, y, col);
    }
  }
  DE::GdipSetClipPath(graphics, path, CombineModeReplace);
  Status st = DE::GdipDrawImageRect(graphics, (GpImage*)bmp, bounds.X, bounds.Y, bounds.Width, bounds.Height);
  DE::GdipResetClip(graphics);
  DE::GdipDisposeImage((GpImage*)bmp);
  if(blendF) free(blendF); if(blendP) free(blendP);
  if(presetC) free(presetC); if(presetP) free(presetP);
  return st;
}
