import numpy as np, pandas as pd, pandapower as pp, json
from pandapower.pypower.makeBdc import makeBdc
from pandapower.pypower.idx_bus import BUS_TYPE
from scipy.optimize import linprog

net=pp.from_json('network.json')
ppc=pp.converter.to_ppc(net, calculate_voltage_angles=False, init='flat')
bus=ppc['bus']; branch=ppc['branch']
Bbus,Bf,Pbusinj,Pfinj,Cft=makeBdc(bus,branch)
nb=bus.shape[0]; nl=branch.shape[0]
slack=int(np.where(bus[:,BUS_TYPE]==3)[0][0]); ns=[i for i in range(nb) if i!=slack]
Binv=np.linalg.inv(Bbus[np.ix_(ns,ns)].toarray())
PTDF=np.zeros((nl,nb)); PTDF[:,ns]=Bf[:,ns].toarray()@Binv
units=pd.read_csv('generators.csv'); pmax=np.zeros(nb)
for b,v in units.groupby('bus')['p_max_mw'].sum().items(): pmax[int(b)]=v
bg=np.zeros(nb)
for _,row in net.load.iterrows(): bg[int(row['bus'])]+=row['p_mw']
B_total=bg.sum(); Pmax=pmax.sum(); e22=np.zeros(nb); e22[22]=1
a_bg=PTDF@(pmax*B_total/Pmax-bg)
a_dc=PTDF@(pmax/Pmax-e22)
normal=pd.read_csv('limits.csv')['normal_mw'].values.astype(float)
h=pd.read_csv('load_profile.csv')['h'].values.astype(float); T=24

# solve flexible again with all data
nvar=1+2*T; iP=0; id=np.arange(1,1+T); ir=np.arange(1+T,1+2*T)
c=np.zeros(nvar); c[iP]=-1
A=[]; b=[]
constr_names=[]
for t in range(T):
  for k in range(nl):
    L=normal[k]; bgf=a_bg[k]*h[t]; dc=a_dc[k]
    row=np.zeros(nvar); row[iP]=dc; row[id[t]]=-dc; row[ir[t]]=dc; A.append(row); b.append(L-bgf); constr_names.append(('flow+',t,k))
    row=np.zeros(nvar); row[iP]=-dc; row[id[t]]=dc; row[ir[t]]=-dc; A.append(row); b.append(L+bgf); constr_names.append(('flow-',t,k))
for t in range(T):
    row=np.zeros(nvar); row[iP]=-0.3; row[id[t]]=1; A.append(row); b.append(0); constr_names.append(('dub',t))
    row=np.zeros(nvar); row[iP]=-0.15; row[ir[t]]=1; A.append(row); b.append(0); constr_names.append(('rub',t))
for t in range(T):
    row=np.zeros(nvar); row[id[:t+1]]=-1; row[ir[:t+1]]=1; A.append(row); b.append(0); constr_names.append(('R<=C',t))
for t in range(T):
    row=np.zeros(nvar)
    if t>=4: row[id[:t-4+1]]=1
    row[ir[:t+1]]=-1; A.append(row); b.append(0); constr_names.append(('Cdelay<=R',t))
Aeq=np.zeros((1,nvar)); Aeq[0,id]=1; Aeq[0,ir]=-1; beq=[0]
res=linprog(c,A_ub=np.array(A),b_ub=np.array(b),A_eq=Aeq,b_eq=beq,bounds=[(0,None)]*nvar,method='highs')
print('status',res.success, -res.fun)
P=res.x[iP]; d=res.x[id]; r=res.x[ir]
slacks=np.array(b)-np.array(A)@res.x
active=np.where(np.abs(slacks)<1e-7)[0]
print('num active',len(active))
for i in active:
    print(i, constr_names[i], 'slack', slacks[i], 'b', b[i])
print('active flow details')
for i in active:
    if constr_names[i][0].startswith('flow'):
        _,t,k=constr_names[i]
        print(i, constr_names[i], 'branch', k, 'normal', normal[k], 'h', h[t], 'D', P-d[t]+r[t], 'flow', a_bg[k]*h[t]+a_dc[k]*(P-d[t]+r[t]))
print('cumulative active')
for i in active:
    if 'R<=C' in constr_names[i][0] or 'Cdelay' in constr_names[i][0]:
        print(i, constr_names[i], 't', constr_names[i][1])
