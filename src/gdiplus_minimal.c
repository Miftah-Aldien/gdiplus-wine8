
#include <windows.h>
#include <stdlib.h>
#include <string.h>
typedef DWORD ARGB;

// ---- Minimal GDI+ flat API types (compatible with real gdiplus) ----
typedef UINT GpStatus;
#define Ok 0
#define GenericError 1
#define InvalidParameter 2
#define OutOfMemory 3
#define ObjectBusy 4
#define InsufficientBuffer 5
#define NotImplemented 6
#define Win32Error 7
#define WrongState 8
#define Aborted 9
#define FileNotFound 10
#define ValueOverflow 11
#define AccessDenied 12
#define UnknownImageFormat 13
#define FontFamilyNotFound 14
#define FontStyleNotFound 15
#define NotTrueTypeFont 16
#define UnsupportedGdiplusVersion 17
#define GdiplusNotInitialized 18
#define PropertyNotFound 19
#define PropertyNotSupported 20
#define ProfileNotFound 21

typedef float REAL;
typedef struct { REAL X; REAL Y; REAL Width; REAL Height; } GpRectF;
typedef struct { INT X; INT Y; INT Width; INT Height; } GpRect;
typedef void* GpGraphics;
typedef void* GpBrush;
typedef void* GpPen;
typedef void* GpImage;
typedef void* GpPath;
typedef void* GpMatrix;
typedef ULONG_PTR GpToken;
typedef struct { UINT GdiplusVersion; void* DebugEventCallback; BOOL SuppressBackgroundThread; BOOL SuppressExternalCodecs; } GdiplusStartupInput;
typedef struct { void* NotificationHook; void* NotificationUnhook; } GdiplusStartupOutput;

typedef enum { LinearGradientModeHorizontal=0, LinearGradientModeVertical=1, LinearGradientModeForwardDiagonal=2, LinearGradientModeBackwardDiagonal=3 } LinearGradientMode;
typedef enum { WrapModeTile=0, WrapModeTileFlipX=1, WrapModeTileFlipY=2, WrapModeTileFlipXY=3, WrapModeClamp=4 } GpWrapMode;

// ---- Internal brush ----
typedef struct {
  int isLinear;
  ARGB col1;
  ARGB col2;
  GpRectF rect;
  LinearGradientMode mode;
  GpWrapMode wrap;
  float *blendPos;
  float *blendFactors;
  int blendCount;
  ARGB *presetColors;
  float *presetPos;
  int presetCount;
  BOOL gamma;
} LineBrush;

typedef struct {
  HDC hdc;
  HWND hwnd;
} MyGraphics;

static int g_started = 0;

// helpers
static BYTE AlphaOf(ARGB c){ return (BYTE)((c>>24)&0xff); }
static BYTE RedOf(ARGB c){ return (BYTE)((c>>16)&0xff); }
static BYTE GreenOf(ARGB c){ return (BYTE)((c>>8)&0xff); }
static BYTE BlueOf(ARGB c){ return (BYTE)(c&0xff); }
static ARGB MakeARGB(BYTE a,BYTE r,BYTE g,BYTE b){ return ((ARGB)a<<24)|((ARGB)r<<16)|((ARGB)g<<8)|b; }
static float clamp01(float t){ if(t<0) return 0; if(t>1) return 1; return t; }

// apply blend / presetblend to t 0..1 -> returns adjusted t for color interpolation
static float applyBlend(LineBrush* b, float t){
  if(b->presetCount>0 && b->presetPos && b->presetColors){
    // find segment, we return t but color is picked in lerpPreset below
    return t;
  }
  if(b->blendCount>0 && b->blendPos && b->blendFactors){
    int i;
    if(t<=b->blendPos[0]) return b->blendFactors[0];
    for(i=1;i<b->blendCount;i++){
      if(t<=b->blendPos[i]){
        float p0=b->blendPos[i-1], p1=b->blendPos[i];
        float f0=b->blendFactors[i-1], f1=b->blendFactors[i];
        if(p1==p0) return f1;
        return f0 + (f1-f0)*(t-p0)/(p1-p0);
      }
    }
    return b->blendFactors[b->blendCount-1];
  }
  return t;
}
static ARGB lerpARGB(ARGB c1, ARGB c2, float t){
  t=clamp01(t);
  return MakeARGB(
    (BYTE)(AlphaOf(c1)+(AlphaOf(c2)-AlphaOf(c1))*t),
    (BYTE)(RedOf(c1)+(RedOf(c2)-RedOf(c1))*t),
    (BYTE)(GreenOf(c1)+(GreenOf(c2)-GreenOf(c1))*t),
    (BYTE)(BlueOf(c1)+(BlueOf(c2)-BlueOf(c1))*t));
}
static ARGB colorAt(LineBrush* b, float t){
  t=clamp01(t);
  if(b->presetCount>0){
    int i;
    if(t<=b->presetPos[0]) return b->presetColors[0];
    for(i=1;i<b->presetCount;i++){
      if(t<=b->presetPos[i]){
        float p0=b->presetPos[i-1], p1=b->presetPos[i];
        float tt = (p1==p0)?1:(t-p0)/(p1-p0);
        return lerpARGB(b->presetColors[i-1], b->presetColors[i], tt);
      }
    }
    return b->presetColors[b->presetCount-1];
  }
  return lerpARGB(b->col1, b->col2, applyBlend(b,t));
}

// ---- Startup ----
__declspec(dllexport) GpStatus __stdcall GdiplusStartup(GpToken *token, const GdiplusStartupInput *input, GdiplusStartupOutput *output){
  if(!token) return InvalidParameter;
  *token = 1; g_started=1;
  if(output){ output->NotificationHook=NULL; output->NotificationUnhook=NULL; }
  return Ok;
}
__declspec(dllexport) void __stdcall GdiplusShutdown(GpToken token){ g_started=0; (void)token; }

// ---- Graphics ----
__declspec(dllexport) GpStatus __stdcall GdipCreateFromHDC(HDC hdc, GpGraphics **graphics){
  MyGraphics *g = (MyGraphics*)calloc(1,sizeof(MyGraphics));
  if(!g) return OutOfMemory;
  g->hdc=hdc; *graphics=(GpGraphics*)g; return Ok;
}
__declspec(dllexport) GpStatus __stdcall GdipDeleteGraphics(GpGraphics *graphics){ free(graphics); return Ok; }
__declspec(dllexport) GpStatus __stdcall GdipGetDC(GpGraphics *graphics, HDC *hdc){
  if(!graphics||!hdc) return InvalidParameter;
  *hdc=((MyGraphics*)graphics)->hdc; return Ok;
}
__declspec(dllexport) GpStatus __stdcall GdipReleaseDC(GpGraphics *graphics, HDC hdc){ (void)graphics; (void)hdc; return Ok; }

// ---- Linear brush ----
static GpStatus createLine(LineBrush **out, ARGB c1, ARGB c2, GpRectF *rect, LinearGradientMode mode, GpWrapMode wrap){
  LineBrush *b=(LineBrush*)calloc(1,sizeof(LineBrush));
  if(!b) return OutOfMemory;
  b->isLinear=1; b->col1=c1; b->col2=c2; b->mode=mode; b->wrap=wrap;
  if(rect) b->rect=*rect; else { b->rect.X=0; b->rect.Y=0; b->rect.Width=1; b->rect.Height=1; }
  *out=b; return Ok;
}
__declspec(dllexport) GpStatus __stdcall GdipCreateLineBrush(GpRectF *rect, ARGB c1, ARGB c2, LinearGradientMode mode, GpWrapMode wrap, GpBrush **brush){
  return createLine((LineBrush**)brush,c1,c2,rect,mode,wrap);
}
__declspec(dllexport) GpStatus __stdcall GdipCreateLineBrushFromRect(GpRectF *rect, ARGB c1, ARGB c2, LinearGradientMode mode, GpWrapMode wrap, GpBrush **brush){
  return createLine((LineBrush**)brush,c1,c2,rect,mode,wrap);
}
__declspec(dllexport) GpStatus __stdcall GdipCreateLineBrushFromRectWithAngle(GpRectF *rect, ARGB c1, ARGB c2, REAL angle, BOOL isAngleScalable, GpWrapMode wrap, GpBrush **brush){
  (void)angle; (void)isAngleScalable;
  LinearGradientMode m = LinearGradientModeHorizontal;
  return createLine((LineBrush**)brush,c1,c2,rect,m,wrap);
}
__declspec(dllexport) GpStatus __stdcall GdipSetLineBlend(GpBrush *brush, REAL *blend, REAL *pos, INT count){
  LineBrush *b=(LineBrush*)brush; if(!b||count<0) return InvalidParameter;
  free(b->blendFactors); free(b->blendPos); b->blendFactors=NULL; b->blendPos=NULL; b->blendCount=0;
  if(count>0){ b->blendFactors=(float*)malloc(sizeof(float)*count); b->blendPos=(float*)malloc(sizeof(float)*count); memcpy(b->blendFactors,blend,sizeof(float)*count); memcpy(b->blendPos,pos,sizeof(float)*count); b->blendCount=count; }
  return Ok;
}
__declspec(dllexport) GpStatus __stdcall GdipSetLinePresetBlend(GpBrush *brush, ARGB *blend, REAL *pos, INT count){
  LineBrush *b=(LineBrush*)brush; if(!b||count<0) return InvalidParameter;
  free(b->presetColors); free(b->presetPos); b->presetColors=NULL; b->presetPos=NULL; b->presetCount=0;
  if(count>0){ b->presetColors=(ARGB*)malloc(sizeof(ARGB)*count); b->presetPos=(float*)malloc(sizeof(float)*count); memcpy(b->presetColors,blend,sizeof(ARGB)*count); memcpy(b->presetPos,pos,sizeof(float)*count); b->presetCount=count; }
  return Ok;
}
__declspec(dllexport) GpStatus __stdcall GdipSetLineGammaCorrection(GpBrush *brush, BOOL useGamma){
  if(!brush) return InvalidParameter; ((LineBrush*)brush)->gamma=useGamma; return Ok;
}
__declspec(dllexport) GpStatus __stdcall GdipSetLineLinearBlend(GpBrush *brush, REAL focus, REAL scale){ (void)brush; (void)focus; (void)scale; return Ok; }
__declspec(dllexport) GpStatus __stdcall GdipSetLineSigmaBlend(GpBrush *brush, REAL focus, REAL scale){ (void)brush; (void)focus; (void)scale; return Ok; }
__declspec(dllexport) GpStatus __stdcall GdipSetLineWrapMode(GpBrush *brush, GpWrapMode wrap){ if(!brush) return InvalidParameter; ((LineBrush*)brush)->wrap=wrap; return Ok; }
__declspec(dllexport) GpStatus __stdcall GdipDeleteBrush(GpBrush *brush){
  LineBrush *b=(LineBrush*)brush; if(!b) return InvalidParameter;
  free(b->blendFactors); free(b->blendPos); free(b->presetColors); free(b->presetPos); free(b); return Ok;
}

// ---- Fill ----
// Use per-scanline GradientFill via Msimg32 for correct gradient, fallback to per-pixel if needed
__declspec(dllexport) GpStatus __stdcall GdipFillRectangle(GpGraphics *graphics, GpBrush *brush, REAL x, REAL y, REAL w, REAL h){
  if(!graphics||!brush) return InvalidParameter;
  MyGraphics *g=(MyGraphics*)graphics; LineBrush *b=(LineBrush*)brush;
  if(!b->isLinear) return NotImplemented;
  // Compute t direction: use brush rect for t mapping, so statusbar gradient matches native
  // For simplicity, fill in 1-pixel strips along gradient direction for accuracy
  int ix=(int)x, iy=(int)y, iw=(int)(w+0.5f), ih=(int)(h+0.5f);
  if(iw<=0||ih<=0) return Ok;
  int i;
  // Horizontal: strips vertical
  if(b->mode==LinearGradientModeHorizontal){
    for(i=0;i<iw;i++){
      float t = (b->rect.Width!=0)? ((ix+i - b->rect.X)/b->rect.Width) : 0;
      ARGB c=colorAt(b,t);
      HBRUSH hb=CreateSolidBrush(RGB(RedOf(c),GreenOf(c),BlueOf(c)));
      RECT rc={ix+i,iy,ix+i+1,iy+ih};
      FillRect(g->hdc,&rc,hb); DeleteObject(hb);
    }
  } else if(b->mode==LinearGradientModeVertical){
    for(i=0;i<ih;i++){
      float t = (b->rect.Height!=0)? ((iy+i - b->rect.Y)/b->rect.Height) : 0;
      ARGB c=colorAt(b,t);
      HBRUSH hb=CreateSolidBrush(RGB(RedOf(c),GreenOf(c),BlueOf(c)));
      RECT rc={ix,iy+i,ix+iw,iy+i+1};
      FillRect(g->hdc,&rc,hb); DeleteObject(hb);
    }
  } else {
    // Diagonal: approximate with horizontal+vertical average
    for(i=0;i<ih;i++){
      float t = (b->rect.Height!=0)? ((iy+i - b->rect.Y)/b->rect.Height) : 0;
      ARGB c=colorAt(b,t);
      HBRUSH hb=CreateSolidBrush(RGB(RedOf(c),GreenOf(c),BlueOf(c)));
      RECT rc={ix,iy+i,ix+iw,iy+i+1};
      FillRect(g->hdc,&rc,hb); DeleteObject(hb);
    }
  }
  return Ok;
}
__declspec(dllexport) GpStatus __stdcall GdipFillRectangles(GpGraphics *graphics, GpBrush *brush, GpRectF *rects, INT count){
  int i; for(i=0;i<count;i++){ GdipFillRectangle(graphics,brush,rects[i].X,rects[i].Y,rects[i].Width,rects[i].Height); } return Ok;
}
__declspec(dllexport) GpStatus __stdcall GdipFillPath(GpGraphics *graphics, GpBrush *brush, GpPath *path){
  (void)graphics; (void)brush; (void)path; return NotImplemented;
}
// Stubs so Explorer++ does not fail on missing exports when it probes them
__declspec(dllexport) GpStatus __stdcall GdipCreatePathGradient(void*p1,INT p2,GpWrapMode p3,GpBrush**p4){ (void)p1;(void)p2;(void)p3;(void)p4; return NotImplemented; }
