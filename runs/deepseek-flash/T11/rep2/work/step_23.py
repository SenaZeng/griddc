import numpy as np, pandas as pd, pickle
C=pickle.load(open('cases.pkl','rb'))['cases']
lp=pd.read_csv('load_profile.csv')
P=158.4; Plo=0.7*P; Phi=1.15*P
def bounds(h):
    lo,hi=Plo,Phi
    for key,(rows,a,c,lm) in C.items():
        A=h*np.asarray(a); Cc=np.asarray(c); Lm=np.asarray(lm)
        up=(Lm-A)/Cc; dn=(-Lm-A)/Cc
        lo_c=np.where(Cc>0, dn, up); hi_c=np.where(Cc>0, up, dn)
        # Cc==0 handled by inf check
        m=np.abs(Cc)<1e-12
        if m.any():
            if (np.abs(A[m])>Lm[m]+1e-9).any(): return None
            lo_c[m]=-np.inf; hi_c[m]=np.inf
        lo=max(lo,lo_c.max()); hi=min(hi,hi_c.min())
    return lo,hi
rows=[]
for h in lp.h.values:
    bd=bounds(h); rows.append(bd if bd else (np.nan,np.nan))
df=pd.DataFrame(rows,columns=['lo','hi']); df['h']=lp.h.values
df['P_in']=(df.lo<=P)&(P<=df.hi)
print(df.describe())
print(df.head(20).to_string())
print("all feasible with P:", df.P_in.all(), "lo>hi hours:", df.index[df.lo>df.hi].tolist())
df.to_csv('bounds.csv',index=False)