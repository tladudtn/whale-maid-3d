#include <math.h>
/* 삼각형을 깊이 비교로 칠함: P (n,3) px,py,z / T (m,3) / val (m) -> out, zbuf (h,w) */
void fill(const float*P,const int*T,const unsigned char*val,int m,int w,int h,float*zb,unsigned char*out){
  for(int i=0;i<m;i++){const float*a=P+3*T[3*i],*b=P+3*T[3*i+1],*c=P+3*T[3*i+2];
    float A=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]); if(fabsf(A)<1e-6f)continue;
    int x0=(int)fmaxf(0,ceilf(fminf(a[0],fminf(b[0],c[0])))),x1=(int)fminf(w-1,floorf(fmaxf(a[0],fmaxf(b[0],c[0]))));
    int y0=(int)fmaxf(0,ceilf(fminf(a[1],fminf(b[1],c[1])))),y1=(int)fminf(h-1,floorf(fmaxf(a[1],fmaxf(b[1],c[1]))));
    for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){
      float u=((b[0]-x)*(c[1]-y)-(b[1]-y)*(c[0]-x))/A,v=((c[0]-x)*(a[1]-y)-(c[1]-y)*(a[0]-x))/A,q=1-u-v;
      if(u<-1e-4f||v<-1e-4f||q<-1e-4f)continue;
      float z=u*a[2]+v*b[2]+q*c[2]; int k=y*w+x; if(z>zb[k]){zb[k]=z;out[k]=val[i];}}}}
