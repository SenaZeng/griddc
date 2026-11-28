script = '''
import numpy as np, pandas as pd, json
import pandapower as pp
from scipy.optimize import linprog
from scipy.sparse import lil_matrix, csr_matrix

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')
task = json.load(open('task.json'))
T=task['hours']; dc_bus=task['bus']; phi=task['phi']; rho=task['rho']; D=task['D']
nb_bus=len(net.bus); buses=list(net.bus.index)

load_base=np.zeros(nb_bus)
for b,p in zip(net.load.bus, net.load.p_mw*net.load.scaling): load_base[b]+=p
Lbase=load_base.sum()
Gtot=gens.p_max_mw.sum()
share=np.zeros(nb_bus)
for b,p in zip(gens.bus,gens.p_max_mw): share[b]+=p/Gtot
u=share*Lbase-load_base
v=share.copy(); v[dc_bus]-=1.0

def flows_for(w):
    n=pp.from_json('network.json')
    n.load.p_mw=0.0; n.gen.p_mw=0.0; n.sgen.p_mw=0.0
    for b in buses:
        if w[b]>0: pp.create_sgen(n,bus=b,p_mw=w[b])
        elif w[b]<0: pp.create_load(n,bus=b,p_mw=-w[b])
    pp.rundcpp(n)
    return np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])

Fu=flows_for(u); Fv=flows_for(v)
lim=limits.normal_mw.values; h=prof.h.values; nbr=len(lim)

# rigid max P
up=np.inf
for t in range(T):
    for k in range(nbr):
        a=Fv[k]; b=h[t]*Fu[k]; L=lim[k]
        if abs(a)<1e-12:
            if abs(b)>L+1e-9: up=-np.inf
        else:
            up=min(up,max((L-b)/a,(-L-b)/a))
    up=min(up,Gtot-h[t]*Lbase)
P_rigid=up

# flexible LP: x=[P,d(1..T),r(1..T)]
n=1+2*T; iP=0; iD=lambda t:1+t; iR=lambda t:1+T+t
nrows=2*nbr*T+2*T+T+(T-D)+T+T
A=lil_matrix((nrows,n)); bvec=[]; r=0
for t in range(T):
    for k in range(nbr):
        a=Fv[k]; base=h[t]*Fu[k]
        A[r,iP]=a; A[r,iD(t)]=-a; A[r,iR(t)]=a; bvec.append(lim[k]-base); r+=1
        A[r,iP]=-a; A[r,iD(t)]=a; A[r,iR(t)]=-a; bvec.append(lim[k]+base); r+=1
for t in range(T):
    A[r,iP]=-phi; A[r,iD(t)]=1; bvec.append(0); r+=1
    A[r,iP]=-rho; A[r,iR(t)]=1; bvec.append(0); r+=1
for t in range(T):
    for s in range(t+1): A[r,iR(s)]=1; A[r,iD(s)]=-1
    bvec.append(0); r+=1
for t in range(D,T):
    for s in range(t-D+1): A[r,iD(s)]=1
    for s in range(t+1): A[r,iR(s)]=-1
    bvec.append(0); r+=1
for t in range(T):
    A[r,iP]=1; A[r,iD(t)]=-1; A[r,iR(t)]=1; bvec.append(Gtot-h[t]*Lbase); r+=1
for t in range(T):
    A[r,iP]=-1; A[r,iD(t)]=1; A[r,iR(t)]=-1; bvec.append(0); r+=1
Aeq=lil_matrix((1,n))
for s in range(T): Aeq[0,iR(s)]=1; Aeq[0,iD(s)]=-1
c=np.zeros(n); c[0]=-1
res=linprog(c,A_ub=csr_matrix(A[:r]),b_ub=np.array(bvec),A_eq=csr_matrix(Aeq),b_eq=[0],
            bounds=[(0,None)]*n,method='highs')
assert res.status==0
P_flex=res.x[0]; d=res.x[1:1+T]; rr=res.x[1+T:]
Pdc=P_flex-d+rr

# verification with full rundcpp, rule A dispatch
def verify(Pdc_vec,label):
    worst=0.0
    for t in range(T):
        n=pp.from_json('network.json')
        tot=h[t]*Lbase+Pdc_vec[t]
        n.load.p_mw=load_base[n.load.bus.values]*h[t]
        pp.create_load(n,bus=dc_bus,p_mw=Pdc_vec[t])
        n.gen.p_mw=gens.p_max_mw.values[:len(n.gen)]/Gtot*tot
        n.sgen.p_mw=gens.p_max_mw.values[len(n.gen):len(n.gen)+len(n.sgen)]/Gtot*tot
        pp.rundcpp(n)
        f=np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])
        viol=np.max(np.abs(f)-lim)
        worst=max(worst,viol)
        # ext_grid should carry its rule-A share
        eg=gens.p_max_mw.values[-1]/Gtot*tot
        assert abs(n.res_ext_grid.p_mw.values[0]-eg)<1e-6
        # linearity check
        assert np.max(np.abs(f-(h[t]*Fu+Pdc_vec[t]*Fv)))<1e-6
    print(label,'max flow violation (MW):',worst)
    return worst

verify(np.full(T,P_rigid),'rigid')
verify(Pdc,'flex')
print('P_rigid =',P_rigid)
print('P_flex  =',P_flex)
json.dump({'value':float(P_flex),'rigid_value':float(P_rigid)},open('answer.json','w'))
'''
open('solve.py','w').write(script)
import subprocess
print(subprocess.run(['python','solve.py'],capture_output=True,text=True).stdout)
print(open('answer.json').read())