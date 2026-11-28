import pandas as pd, numpy as np
Hs=dict(np.load('Hs.npz')); m=np.load('model.npz'); gfrac=m['gfrac']; load=m['load']
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
nb=len(gfrac); T=len(lp)
normal=lim.normal_mw.values; emerg=lim.emergency_mw.values
P=157.3
e7=np.zeros(nb); e7[7]=1.0
gv = gfrac - e7
# per-state: rows = branches (38), but limit vector
states=[]
states.append(('none', Hs['none'], normal))
for k in range(38):
    bid=lim.branch_id[k]
    Hc=Hs[bid]
    em=emerg.copy(); em[k]=np.inf
    states.append((bid,Hc,em))
Pcgrid=None
Ls = lp.h.values*load.sum()
A = np.zeros((T,38)); C = np.zeros((T,38))
lows=np.full(T,-np.inf); highs=np.full(T,np.inf)
worst=None
bad=[]
for t in range(T):
    h=lp.h.values[t]; L=Ls[t]
    p0 = gfrac*L - load*h   # injection at Pc=0
    for name,H,lmv in states:
        a=H@p0; c=H@gv
        for i in range(38):
            if lmv[i]==np.inf: continue
            if abs(c[i])<1e-12:
                if abs(a[i])>lmv[i]+1e-9: bad.append((t,name,i,a[i],lmv[i]))
                continue
            b1=(-lmv[i]-a[i])/c[i]; b2=(lmv[i]-a[i])/c[i]
            lo,hi=min(b1,b2),max(b1,b2)
            if lo>lows[t]: lows[t]=lo
            if hi<highs[t]: highs[t]=hi
print("violations with no flexibility:", len(bad), bad[:5])
print("lows", lows.min(), lows.max(), "highs", highs.min(), highs.max())
print("hours with lo>hi:", np.sum(lows>highs), np.sum(lows>highs+1e-9))
np.savez('bounds.npz', lows=lows, highs=highs, Ls=Ls, h=lp.h.values)
print(pd.DataFrame({'t':lp.hour,'h':lp.h.values,'lo':lows,'hi':highs}).head(20).to_string())
print("max lo", lows.argmax(), lows.max(), "min hi", highs.argmin(), highs.min())
