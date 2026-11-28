import numpy as np, pandas as pd, pickle
C=pickle.load(open('cases.pkl','rb'))['cases']
h=0.6231
viol=[]
for key,(rows,a,c,lm) in C.items():
    for j in range(len(rows)):
        A=h*a[j]; Cc=c[j]; Lm=lm[j]
        if abs(Cc)<1e-9: 
            if abs(A)>Lm: viol.append((key,rows[j],'C0',A,Lm))
        else:
            u=(Lm-A)/Cc; v=(-Lm-A)/Cc
            lo_,hi_=(u,v) if Cc>0 else (v,u)
            if lo_> -1e6 or hi_<1e6: pass
            viol.append((key,rows[j],round(A,2),round(Cc,4),round(Lm,2),round(lo_,1),round(hi_,1)))
v=pd.DataFrame(viol,columns=['case','row','A','C','Lm','lo','hi'])
print(v.head(20).to_string())
print(v[['lo','hi']].describe())
print(v.sort_values('lo',ascending=False).head(10).to_string())
print(v.sort_values('hi').head(10).to_string())