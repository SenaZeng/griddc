import numpy as np, pandas as pd, pickle
C=pickle.load(open('cases.pkl','rb'))['cases']; lp=pd.read_csv('load_profile.csv')
P=158.4
def hibound(h):
    hi=1.15*P
    for key,(rows,a,c,lm) in C.items():
        A=h*np.asarray(a); Cc=np.asarray(c); Lm=np.asarray(lm)
        up=(Lm-A)/Cc; dn=(-Lm-A)/Cc
        hi_c=np.where(Cc>0, up, dn); lo_c=np.where(Cc>0, dn, up)
        m=np.abs(Cc)<1e-12
        if m.any():
            assert (np.abs(A[m])<=Lm[m]+1e-9).all()
            hi_c[m]=np.inf; lo_c[m]=-np.inf
        hi=min(hi,hi_c.min())
    return hi
hi=np.array([hibound(h) for h in lp.h.values])
s=P-np.minimum(hi,1.15*P)
print("hi min/max", hi.min(), hi.max())
print("s positive hours:", np.where(s>0.5)[0].tolist())
print("sum s:", s.sum(), "sum pos:", s[s>0].sum(), "sum neg:", s[s<0].sum())
np.save('s.npy', s); np.save('hi.npy',hi)