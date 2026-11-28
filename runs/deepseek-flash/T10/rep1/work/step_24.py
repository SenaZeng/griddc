import numpy as np, pandas as pd, pandapower as pp, copy, json
A=np.load('A.npy');B=np.load('B.npy');ub=np.load('ub.npy');lb=np.load('lb.npy');T=len(ub)
x=np.load('lpsol3.npy'); P=x[0];D=x[1:1+T];r=x[1+T:1+2*T];C=x[1+2*T:1+3*T];R=x[1+3*T:1+4*T]
X=P-D+r; h=pd.read_csv('load_profile.csv').h.values; lim=pd.read_csv('limits.csv').normal_mw.values
F=A[:,None]*h[None,:]+B[:,None]*X[None,:]
print("branch viol max",(np.abs(F)-lim[:,None]).max())
print("rules check: d in [0,.3P]",D.min()>=-1e-9,D.max(),0.3*P," r in [0,.15P]",r.min()>=-1e-9,r.max(),0.15*P)
print("x>=0",X.min()>0,"sum d",D.sum(),"cap",0.001*P*T,"end R-C",R[-1]-C[-1])
print("max C(t-6)-R(t)",max(C[t-6]-R[t] for t in range(6,T)),"max R-C",(R-C).max())
# pandapower spot check on 40 tightest hours
net=pp.from_json('network.json'); g=pd.read_csv('generators.csv'); Gt=g.p_max_mw.sum(); nb=24
Gen=np.zeros(nb)
for _,row in g.iterrows(): Gen[int(row.bus)]+=row.p_max_mw
load=np.zeros(nb)
for _,row in net.load.iterrows(): load[int(row.bus)]+=row.p_mw
def sim(t,xv):
    n=copy.deepcopy(net)
    n.load['p_mw']=0.0; n.gen['p_mw']=0.0; n.sgen['p_mw']=0.0; n.shunt['p_mw']=0.0
    L=load.sum()*h[t]; Pinj=Gen*(L+xv)/Gt-load*h[t]; Pinj[6]-=xv
    n.sgen=pd.DataFrame({'name':None,'bus':np.arange(nb),'p_mw':Pinj,'q_mvar':0.0,'in_service':True,'type':None,'scaling':1.0,'controllable':False})
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])
tight=np.argsort(-(np.abs(F)-lim[:,None]).max(axis=0))[:40]
mx=-1e9
for t in tight:
    fl=sim(int(t),X[t]); mx=max(mx,(np.abs(fl)-lim).max())
print("pandapower max viol over 40 tightest hours:",mx)
Prig=float(ub.min())
print("FINAL", repr(P), repr(Prig))
json.dump({"value":round(float(P),6),"rigid_value":round(Prig,6)},open('answer.json','w'),indent=1)
print(open('answer.json').read())
