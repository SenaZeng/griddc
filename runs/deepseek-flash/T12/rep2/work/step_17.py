import pandas as pd, numpy as np
Hs=dict(np.load('Hs.npz')); m=np.load('model.npz'); gfrac=m['gfrac']; load=m['load']
lim=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
nb=len(gfrac); T=len(lp)
normal=lim.normal_mw.values; emerg=lim.emergency_mw.values
P=157.3
e7=np.zeros(nb); e7[7]=1.0
gv=gfrac-e7
states=[('none', Hs['none'], normal)]
for k in range(38):
    bid=lim.branch_id[k]
    if bid not in Hs: 
        print("skip",bid); continue
    em=emerg.copy(); em[k]=np.inf
    states.append((bid,Hs[bid],em))
print("states",len(states))
lows=np.full(T,-np.inf); highs=np.full(T,np.inf); bad=[]
tight=np.zeros((T,38))
for t in range(T):
    h=lp.h.values[t]; L=h*load.sum()
    p0=gfrac*L-load*h
    for name,H,lmv in states:
        a=H@p0; c=H@gv
        for i in range(38):
            if lmv[i]==np.inf: continue
            if abs(c[i])<1e-12:
                if abs(a[i])>lmv[i]+1e-9: bad.append((t,name,i,a[i],lmv[i]))
                continue
            b1=(-lmv[i]-a[i])/c[i]; b2=(lmv[i]-a[i])/c[i]
            lo,hi=min(b1,b2),max(b1,b2)
            lows[t]=max(lows[t],lo); highs[t]=min(highs[t],hi)
print("hard violations:",len(bad), bad[:5])
print("lows range", lows.min(), lows.max(), "highs range", highs.min(), highs.max())
print("infeasible hours", np.sum(lows>highs))
np.savez('bounds.npz', lows=lows, highs=highs, h=lp.h.values)
df=pd.DataFrame({'t':lp.hour,'h':lp.h.values,'lo':lows.round(2),'hi':highs.round(2)})
print(df.to_string())
