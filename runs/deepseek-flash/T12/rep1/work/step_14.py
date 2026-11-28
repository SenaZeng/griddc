import numpy as np, pandas as pd, pandapower as pp
from scipy.optimize import linprog
z=np.load('intervals.npz'); Lo,Hi,h=z['Lo'],z['Hi'],z['h']
T=len(h); P=157.3; rho=0.15
A=[];b=[]
for t in range(T):
    row=np.zeros(2*T); row[t]=-1; row[T+t]=1
    A.append(row); b.append(Hi[t]-P); A.append(-row); b.append(P-Lo[t]); A.append(row.copy()); b.append(P)
for t in range(T):
    row=np.zeros(2*T); row[:t+1]=-1; row[T:T+t+1]=1; A.append(row); b.append(0.0)
    if t-6>=0:
        row=np.zeros(2*T); row[:t-6+1]=1; row[T:T+t+1]=-1; A.append(row); b.append(0.0)
row=np.zeros(2*T); row[:T]=-1; row[T:]=1; A.append(row); b.append(0.0); A.append(-row); b.append(0.0)
A=np.array(A);b=np.array(b)
phi=0.0566761129
res=linprog(np.zeros(2*T),A_ub=A,b_ub=b,bounds=[(0,phi*P)]*T+[(0,rho*P)]*T,method='highs')
d=res.x[:T]; r=res.x[T:]; p=P-d+r
net0=pp.from_json('network.json'); gens=pd.read_csv('generators.csv'); lims=pd.read_csv('limits.csv')
nb=len(net0.bus); pm={b_:0.0 for b_ in range(nb)}
for rr in gens.itertuples(): pm[rr.bus]=pm.get(rr.bus,0)+rr.p_max_mw
tot=sum(gens.p_max_mw); ratio=np.array([pm[b_]/tot for b_ in range(nb)])
lbase=np.zeros(nb)
for rr in net0.load.itertuples(): lbase[rr.bus]+=rr.p_mw
L=lbase.sum()
branches=[f'line_{i}' for i in range(33)]+[f'trafo_{i}' for i in range(5)]
norm=pd.Series(lims.normal_mw.values,index=lims.branch_id.values)[branches].values
emer=pd.Series(lims.emergency_mw.values,index=lims.branch_id.values)[branches].values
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
worst=-1e9
sel=[int(np.argmax(d)),41,42,45,46,47,148,0,167]
for t in sel:
    x=ratio*(h[t]*L+p[t])-h[t]*lbase-p[t]*np.eye(nb)[7]
    f=flows(x); worst=max(worst,np.nanmax(np.abs(f)/norm))
    for k,i in [('line',i) for i in range(33)]+[('trafo',i) for i in range(5)]:
        fo=[None]; ff=flows(x,(k,i))
        r_=np.nanmax(np.abs(ff)/emer)
        worst=max(worst,r_)
print('worst ratio (must be <=1):',worst)
print('d>0 hours',np.sum(d>1e-9),'r>0 hours',np.sum(r>1e-9))