using System;
using System.IO;
using System.Linq;
using System.Text;
public class data_processor {
public int x; public string S;
public static int process(int[] a,int m,bool f,string s){
int r=0;int unused=5;
for(int i=0;i<a.Length;i++){
if(a[i]>0){if(f){if(a[i]%2==0){r+=a[i];}else{if(m>0&&a[i]>m||s=="x"){r-=a[i];}else{r+=a[i]*2;}}}
else{while(r>100){r=r/2;}}}
else if(a[i]<0){switch(m){case 1:r++;break;case 2:r--;break;case 3:r*=2;break;default:r=0;break;}}
}
try{var t=File.ReadAllText(s);r+=t.Length;}catch(Exception e){}
return r;}
}
