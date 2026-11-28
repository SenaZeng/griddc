import numpy as np, pandas as pd, pandapower as pp, json
z=np.load('intervals.npz'); Lo,Hi,h=z['Lo'],z['Hi'],z['h']
T=len(h); P=157.3
from scipy.optimize import linprog
A=[];b=[]
for t in range(T):
    row=np.zeros(2*T); row[t]=-1; row[T+t]=1
    A.append(row); b.append(Hi[t]-P); A.append(-row); b.append(P-Lo[t]); A.append(row.copy()); b.append(P)
for t in range(T):
    row=np.zeros(2*T); row[:t+1]=-1; row[T:T+t+1]=1; A.append(row); b.append(0.0)
    if t-6>=0:
        row=np.zeros(2*T); row[:t-6+1]=1; row[T:T+t+1]=-1; A.append(row); b.append(0.0)
row=np.zeros(2*T); row[:T]=-1; row[T:]=1; A.append(row); b.append(0.0); A.append(-row); b.append(0.0)
phi=0.0566761129
res=linprog(np.zeros(2*T),A_ub=np.array(A),b_ub=np.array(b),bounds=[(0,phi*P)]*T+[(0,0.15*P)]*T,method='highs')
print(res.status)
d=res.x[:T]; r=res.x[T:]; p=P-d+r
print('p range',p.min(),p.max(),'d max',d.max(),'r max',r.max())
print('viol',np.max(np.maximum(p-Hi,0)), np.max(np.maximum(Lo-p,0)))
print('C-R end', (d.sum()-r.sum()))
# validate linear model vs pandapower on random combos
net0=pp.from_json('network.json'); gens=pd.read_csv('generators.csv')
nb=len(net0.bus); pmax={b:0.0 for b in range(nb)}
for rr in gens.itertuples(): pmax[rr.bus]=pmax.get(rr.bus,0)+rr.p_max_mw
tot=sum(gens.p_max_mw); ratio=np.array([pmax[b]/tot for b in range(nb)])
lbase=np.zeros(nb)
for rr in net0.load.itertuples(): lbase[rr.bus]+=rr.p_mw
L=lbase.sum()
dc=np.load('coef.npz')
def flows(x,out=None):
    net=pp.from_json('network.json'); net.load['p_mw']=0.0; net.gen['p_mw']=0.0; net.sgen['p_mw']=0.0
    for bb,v in enumerate(x):
        if abs(v)>1e-12: pp.create_sgen(net,bb,p_mw=float(v),q_mvar=0.0)
    if out:
        k,i=out
        if k=='line': net.line.at[i,'in_service']=False
        else: net.trafo.at[i,'in_service']=False
    pp.rundcpp(net)
    f=[net.res_line.at[i,'p_from_mw'] if net.line.at[i,'in_service'] else np.nan for i in net.line.index]
    f+=[net.res_trafo.at[i,'p_hv_mw'] if net.trafo.at[i,'in_service'] else np.nan for i in net.trafo.index]
    return np.array(f,float)
mx=0
for t in [41,10,150,167]:
    for out in [None,('line',8),('trafo',0),('line',20)]:
        x=ratio*(h[t]*L+p[t])-h[t]*lbase-p[t]*np.eye(nb)[7]
        f=flows(x,out)
        s='base' if out is None else f'{out[0]}_{out[1]}'
        pred=dc['a_'+s]*h[t]+dc['b_'+s]*p[t]
        e=np.nanmax(np.abs(f-pred)); mx=max(mx,e)
print('max dev',mx)