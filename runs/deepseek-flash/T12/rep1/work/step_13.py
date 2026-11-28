import numpy as np, pandas as pd
z=np.load('intervals.npz'); Lo,Hi,h=z['Lo'],z['Hi'],z['h']
d=np.load('coef.npz'); lims=pd.read_csv('limits.csv')
branches=[f'line_{i}' for i in range(33)]+[f'trafo_{i}' for i in range(5)]
norm=pd.Series(lims.normal_mw.values,index=lims.branch_id.values)[branches].values
emer=pd.Series(lims.emergency_mw.values,index=lims.branch_id.values)[branches].values
P=157.3
for t in [41,42,43,44,45,46,47,148]:
    gg=[]
    for st in d.files:
        if not st.startswith('a_'): continue
        s=st[2:]; a=d['a_'+s]; b=d['b_'+s]; Lv=norm if s=='base' else emer
        for k in np.where(~np.isnan(a))[0]:
            if abs(b[k])<1e-12: continue
            p1=(Lv[k]-a[k]*h[t])/b[k]; p2=(-Lv[k]-a[k]*h[t])/b[k]
            gg.append((min(p1,p2),max(p1,p2),s,branches[k]))
    up=min(gg,key=lambda x:x[1]); lo=max(gg,key=lambda x:x[0])
    print(t, h[t].round(3), 'Lo',round(Lo[t],2),'Hi',round(Hi[t],2),'| binding up:',up[2],up[3],round(up[1],2),'| binding lo:',lo[2],lo[3],round(lo[0],2))