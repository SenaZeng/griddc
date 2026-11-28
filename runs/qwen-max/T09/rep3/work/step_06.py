import numpy as np, pandas as pd, pandapower as pp, json
from scipy import sparse
from scipy.optimize import linprog
d=np.load('coef.npz'); a,b,L,h=d['a'],d['b'],d['L'],d['h']
lim=pd.read_csv('limits.csv'); gens=pd.read_csv('generators.csv')
T=len(h)
print('h max', h.max(), 'hours near peak:', np.where(h>h.max()-0.02)[0]+1)
print(h.reshape(7,24).round(3))
# recompute flex solution and find binding constraints
n=1+2*T
rows=[];cols=[];vals=[];rhs=[];tags=[]
def addrow(e,u,tag):
    r=len(rhs)
    for c,v in e: rows.append(r);cols.append(c);vals.append(v)
    rhs.append(u);tags.append(tag)
for l in range(len(L)):
    for t in range(T):
        ah=a[l]*h[t]
        addrow([(0,b[l]),(1+t,-b[l]),(1+T+t,b[l])],L[l]-ah,('pos',l,t))
        addrow([(0,-b[l]),(1+t,b[l]),(1+T+t,-b[l])],L[l]+ah,('neg',l,t))
for t in range(T):
    addrow([(0,-0.3),(1+t,1.0)],0.0,('db',t))
    addrow([(0,-0.15),(1+T+t,1.0)],0.0,('rb',t))
for t in range(1,T+1):
    addrow([(1+s,-1.0) for s in range(t)]+[(1+T+s,1.0) for s in range(t)],0.0,('RC',t))
    k=max(0,t-6)
    addrow([(1+s,1.0) for s in range(k)]+[(1+T+s,-1.0) for s in range(t)],0.0,('CR',t))
A=sparse.coo_matrix((vals,(rows,cols)),shape=(len(rhs),n)).tocsr()
Aeq=sparse.coo_matrix(([1.0]*T+[-1.0]*T,([0]*(2*T),list(range(1,1+2*T)))),shape=(1,n)).tocsr()
res=linprog(np.array([-1.0]+[0.]*(n-1)),A_ub=A,b_ub=np.array(rhs),A_eq=Aeq,b_eq=[0.],bounds=[(0,None)]*n,method='highs')
P=res.x[0];dd=res.x[1:1+T];rr=res.x[1+T:]
slack=np.array(rhs)-A@res.x
bind=[tags[i] for i in np.where(slack<1e-6)[0]]
print('binding flow constraints:', [t for t in bind if t[0] in ('pos','neg')][:20])
for tag in bind:
    if tag[0] in ('pos','neg'):
        print(tag, lim.branch_id[tag[1]], 'hour',tag[2]+1,'h=',h[tag[2]])
x=P-dd+rr
print('x around peak hours:', [(t+1,round(h[t],4),round(x[t],3),round(dd[t],3),round(rr[t],3)) for t in range(T) if dd[t]>1e-6 or rr[t]>1e-6][:40])
# independent pandapower check at a binding hour
net=pp.from_json('network.json')
orig=pp.from_json('network.json')
cap=gens.p_max_mw.sum()
t0=[t for tag in bind if tag[0] in('pos','neg') for t in [tag[2]]][0]
net.load['p_mw']=orig.load.p_mw.to_numpy()*h[t0]
pp.create_load(net,bus=0,p_mw=x[t0])
tot=orig.load.p_mw.sum()*h[t0]+x[t0]
for i in net.gen.index:
    pm=gens.loc[gens.gen_id==f'gen_{i}','p_max_mw'].iloc[0]; net.gen.at[i,'p_mw']=pm*tot/cap
for i in net.sgen.index:
    pm=gens.loc[gens.gen_id==f'sgen_{i}','p_max_mw'].iloc[0]; net.sgen.at[i,'p_mw']=pm*tot/cap
pp.rundcpp(net)
f=np.array([net.res_line.at[int(bid.split('_')[1]),'p_from_mw'] if bid.startswith('line') else net.res_trafo.at[int(bid.split('_')[1]),'p_hv_mw'] for bid in lim.branch_id])
print('pp check max ratio', (np.abs(f)/L).max(), 'err vs linear', np.abs(f-(a*h[t0]+b*x[t0])).max())
print('P flex', P)