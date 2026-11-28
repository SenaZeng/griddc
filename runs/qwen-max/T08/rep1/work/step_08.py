import pandapower as pp, pandas as pd, numpy as np, json
from scipy.optimize import linprog

fA=np.load('fA.npy'); fB=np.load('fB.npy')
limits=pd.read_csv('limits.csv'); prof=pd.read_csv('load_profile.csv')
lim=limits.normal_mw.values; h=prof.h.values; T=24
lb=np.zeros(T); ub=np.zeros(T)
for t in range(T):
    a=h[t]*fA; lo,hi=0.0,np.inf
    for j in range(len(lim)):
        if abs(fB[j])>1e-12:
            x1=(lim[j]-a[j])/fB[j]; x2=(-lim[j]-a[j])/fB[j]
            lo=max(lo,min(x1,x2)); hi=min(hi,max(x1,x2))
    lb[t],ub[t]=lo,hi
nv=1+2*T; c=np.zeros(nv); c[0]=-1
A=[];b=[]
for t in range(T):
    r=np.zeros(nv); r[0]=1; r[1+t]=-1; r[1+T+t]=1; A.append(r); b.append(ub[t])
    r=np.zeros(nv); r[0]=-1; r[1+t]=1; r[1+T+t]=-1; A.append(r); b.append(-lb[t])
    r=np.zeros(nv); r[1+t]=1; r[0]=-0.3; A.append(r); b.append(0)
    r=np.zeros(nv); r[1+T+t]=1; r[0]=-0.15; A.append(r); b.append(0)
    r=np.zeros(nv); r[1+T:1+T+t+1]=1; r[1:1+t+1]=-1; A.append(r); b.append(0)
    if t+1-4>0:
        r=np.zeros(nv); r[1:1+(t+1-4)]=1; r[1+T:1+T+t+1]=-1; A.append(r); b.append(0)
Aeq=np.zeros((1,nv)); Aeq[0,1:1+T]=1; Aeq[0,1+T:]=-1
res=linprog(c,A_ub=np.array(A),b_ub=np.array(b),A_eq=Aeq,b_eq=[0],bounds=[(0,None)]*nv,method='highs')
P=res.x[0]; d=res.x[1:1+T]; r=res.x[1+T:]; x=P-d+r
print('P =',P,'rigid =',ub.min())
print('d',np.round(d,4)); print('r',np.round(r,4))
# rule checks
assert np.all(d>=-1e-9) and np.all(d<=0.3*P+1e-9)
assert np.all(r>=-1e-9) and np.all(r<=0.15*P+1e-9)
assert abs(d.sum()-r.sum())<1e-8
for t in range(T):
    assert np.cumsum(r)[t] <= np.cumsum(d)[t]+1e-8
    if t>=4: assert np.cumsum(d)[t-4] <= np.cumsum(r)[t]+1e-8
assert np.all(x>=-1e-9)

gens=pd.read_csv('generators.csv'); net0=pp.from_json('network.json')
L=net0.load.p_mw.sum(); pmax_total=gens.p_max_mw.sum()
worst=0
for t in range(T):
    n=pp.from_json('network.json')
    n.load.p_mw*=h[t]; n.load.scaling=1.0
    n.gen.p_mw=0.0; n.sgen.p_mw=0.0; n.gen.vm_pu=1.0; n.ext_grid.vm_pu=1.0
    total=h[t]*L+x[t]
    for _,g in gens.iterrows():
        pid,bus,pm=g.gen_id,g.bus,g.p_max_mw; p=pm/pmax_total*total
        if pid.startswith('gen_'): n.gen.at[int(pid[4:]),'p_mw']=p
        elif pid.startswith('sgen_'): n.sgen.at[int(pid[5:]),'p_mw']=p
        else: pp.create_gen(n,bus=bus,p_mw=p,vm_pu=1.0)
    pp.create_load(n,bus=22,p_mw=x[t],q_mvar=0.0)
    pp.rundcpp(n)
    f=np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])
    worst=max(worst,np.max(np.abs(f)/lim))
print('direct pandapower check worst |flow|/limit =',worst)
assert worst<=1+1e-9
# rigid check
Pr=ub.min()
for t in range(T):
    assert Pr<=ub[t]+1e-9
json.dump({'value':float(P),'rigid_value':float(ub.min())},open('answer.json','w'))
print(open('answer.json').read())