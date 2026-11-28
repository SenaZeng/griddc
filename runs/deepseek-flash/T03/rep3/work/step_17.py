import pickle, pandas as pd, numpy as np
res=pickle.load(open('res.pkl','rb')); LIM=pd.read_csv('limits.csv').set_index('branch_id')
branches=list(LIM.index); Pb=144.89807011007
rows=[]
for out,r in res.items():
    if r[0]=='disconnected': continue
    f0,f1,_,_=r
    for b in branches:
        a=f0[b]; k=(f1[b]-f0[b])/100.0
        lim=LIM.loc[b,'normal_mw'] if out is None else LIM.loc[b,'emergency_mw']
        rows.append((out,b,a+k*Pb,lim,abs(a+k*Pb)/lim))
df=pd.DataFrame(rows,columns=['out','br','flow','lim','ratio']).sort_values('ratio',ascending=False)
print(df.head(8).to_string())
