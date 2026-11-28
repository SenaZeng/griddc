import pickle, pandas as pd, numpy as np
res = pickle.load(open('res.pkl','rb'))
LIM = pd.read_csv('limits.csv'); LIM=LIM.set_index('branch_id')
branches=list(LIM.index)
eps=0
rows=[]
lo=0.0; hi=np.inf
for out,r in res.items():
    if r[0]=='disconnected': continue
    f0,f1,lin,sl=r
    for b in branches:
        a=f0[b]; k=f1[b]-f0[b]
        lim = LIM.loc[b,'normal_mw'] if out is None else LIM.loc[b,'emergency_mw']
        # |a+k*Pdc| <= lim
        if abs(k)<1e-12:
            if abs(a)>lim+1e-9: print('INFEASIBLE at Pdc unconstrained', out,b,a,lim)
            continue
        x1=(-lim-a)/k; x2=(lim-a)/k
        loB, hiB = min(x1,x2), max(x1,x2)
        lo=max(lo,loB); hi=min(hi,hiB)
        rows.append((out,b,a,k,lim,loB,hiB))
print('lo',lo,'hi',hi)
df=pd.DataFrame(rows,columns=['out','br','a','k','lim','loB','hiB'])
print(df.sort_values('hiB').head(15))
print(df.sort_values('loB',ascending=False).head(10))
