# Consolidated solution script (kept alongside answer.json)
code = '''
# T10 solution: max data-center rated power at bus 6, DC flow, rule A dispatch.
# flow_l(t) = h(t)*A_l + x(t)*B_l  (A,B from pandapower rundcpp PTDF, verified)
# rigid:  P = min_t Xhi(t)
# flex:   LP over P, d(t), backlog B(t); x(t)=P+B(t-1)-B(t), r(t)=d(t)+B(t-1)-B(t)
#         B(t)<=sum_{s=t-5..t} d(s)  <=>  C(t-6)<=R(t);  B(t)>=0 <=> R(t)<=C(t)
#         sum d <= 0.001*P*T;  B(0)=B(T)=0
import pandapower as pp, pandas as pd, numpy as np, scipy.sparse as sp, json
from scipy.optimize import linprog
limits = pd.read_csv('limits.csv'); gens = pd.read_csv('generators.csv')
h = pd.read_csv('load_profile.csv')['h'].values; T = len(h)
net0 = pp.from_json('network.json'); nb = len(net0.bus); nl = len(limits)
def branch_flow(net):
    out=[]
    for bid in limits.branch_id:
        typ,idx = bid.split('_'); idx=int(idx)
        out.append(net.res_line.loc[idx,'p_from_mw'] if typ=='line' else net.res_trafo.loc[idx,'p_hv_mw'])
    return np.array(out)
pmax = gens.p_max_mw.values; alpha = np.zeros(nb)
for b,pm in zip(gens.bus.values,pmax): alpha[b]+=pm/pmax.sum()
load_bus = np.zeros(nb)
for b,p in zip(net0.load.bus.values, net0.load.p_mw.values): load_bus[b]+=p
L1 = load_bus.sum()
net = pp.from_json('network.json')
net.load.p_mw=0.0; net.gen.p_mw=0.0; net.sgen.p_mw=0.0
tmp = pp.create_load(net,bus=0,p_mw=1.0); PTDF=np.zeros((nl,nb))
for k in range(nb):
    net.load.at[tmp,'bus']=k; pp.rundcpp(net); PTDF[:,k]=-branch_flow(net)
A = PTDF@(alpha*L1-load_bus); injx=alpha.copy(); injx[6]-=1; B = PTDF@injx
F = limits.normal_mw.values
Xhi=np.full(T,np.inf); Xlo=np.full(T,-np.inf)
for l in range(nl):
    a=h*A[l]; b=B[l]; Fl=F[l]
    if abs(b)<1e-12: continue
    if b>0: Xhi=np.minimum(Xhi,(Fl-a)/b); Xlo=np.maximum(Xlo,(-Fl-a)/b)
    else:   Xhi=np.minimum(Xhi,(Fl+a)/(-b)); Xlo=np.maximum(Xlo,(Fl-a)/b)
Xlo=np.maximum(Xlo,0.0); rigid=float(Xhi.min())
phi,rho,D,eps=0.3,0.15,6,0.001
nv=2*T+1; rows=[];cols=[];vals=[];ub=[]
def addrow(es,rhs):
    r=len(ub)
    for c,v in es: rows.append(r);cols.append(c);vals.append(v)
    ub.append(rhs)
iP=0; iD=lambda t:t; iB=lambda t:T+t
for t in range(1,T+1):
    Bp=iB(t-1) if t>1 else None; Bt=iB(t)
    e=[(iP,1.0),(Bt,-1.0)]+([(Bp,1.0)] if Bp is not None else [])
    addrow(e,Xhi[t-1]); addrow([(c,-v) for c,v in e],-Xlo[t-1])
    addrow([(iD(t),1.0),(iP,-phi)],0.0)
    er=[(iD(t),1.0),(Bt,-1.0)]+([(Bp,1.0)] if Bp is not None else [])
    addrow(er+[(iP,-rho)],0.0); addrow([(c,-v) for c,v in er],0.0)
    addrow([(Bt,1.0)]+[(iD(s),-1.0) for s in range(max(1,t-D+1),t+1)],0.0)
addrow([(iD(t),1.0) for t in range(1,T+1)]+[(iP,-eps*T)],0.0)
Aub=sp.coo_matrix((vals,(rows,cols)),shape=(len(ub),nv)).tocsr()
bounds=[(0,None)]*(2*T)+[(0,0)]
c=np.zeros(nv); c[0]=-1
res=linprog(c,A_ub=Aub,b_ub=np.array(ub),bounds=bounds,method='highs')
assert res.status==0
json.dump({'value':float(res.x[0]),'rigid_value':rigid},open('answer.json','w'))
print(res.x[0], rigid)
'''
open('solve.py','w').write(code)
print('saved solve.py')
print(open('answer.json').read())