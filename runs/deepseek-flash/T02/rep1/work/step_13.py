import json, copy, numpy as np, pandas as pd, pandapower as pp
from scipy.optimize import linprog
H=np.load('H.npy'); gens=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv')
net=pp.from_json('network.json')
load_bus=np.zeros(24)
for _,r in net.load.iterrows(): load_bus[r.bus]+=r.p_mw
nu=len(gens); nb=24; nbr=H.shape[0]
A=np.zeros((nb,nu))
for j,(_,r) in enumerate(gens.iterrows()): A[r.bus,j]=1.0
pmax=gens.p_max_mw.values
n=nu+1
c=np.zeros(n); c[-1]=-1
Aeq=np.zeros((1,n)); Aeq[0,:nu]=1.0; Aeq[0,nu]=-1.0
HA=H@A; Hl=H@load_bus
for EPS in [0.0, 2e-4, 5e-4]:
    lim=limits.normal_mw.values-EPS
    Aub=[];bub=[]
    for b in range(nbr):
        row=np.zeros(n); row[:nu]=HA[b]; row[nu]=-H[b,8]
        Aub.append(row); bub.append(lim[b]+Hl[b])
        Aub.append(-row); bub.append(lim[b]-Hl[b])
    bounds=[(0,pmax[j]) for j in range(nu)]+[(0,None)]
    res=linprog(c,A_ub=np.array(Aub),b_ub=np.array(bub),A_eq=Aeq,b_eq=[load_bus.sum()],bounds=bounds,method='highs')
    x=np.round(res.x[:nu],6); dc=round(x.sum()-load_bus.sum(),6)
    # independent check with rundcpp
    nn=copy.deepcopy(net)
    nn.gen['p_mw']=0.0; nn.sgen['p_mw']=0.0; nn.sgen['q_mvar']=0.0
    for i in range(len(nn.gen)): nn.gen.loc[i,'p_mw']=x[i]
    for i in range(len(nn.sgen)): nn.sgen.loc[i,'p_mw']=x[len(nn.gen)+i]
    nn.ext_grid.loc[0,'p_mw']=x[-1]
    nn.load.loc[len(nn.load)]=dict(name=None,bus=8,p_mw=dc,q_mvar=0.0,const_z_percent=0,const_i_percent=0,scaling=1.0,in_service=True,type=None,controllable=False)
    pp.rundcpp(nn)
    f=np.concatenate([nn.res_line.p_from_mw.values,nn.res_trafo.p_hv_mw.values])
    print(EPS, dc, 'worst margin', (limits.normal_mw.values-np.abs(f)).min(), 'max/g', x.max()/pmax.max() if False else (x<=pmax+1e-9).all())
    if EPS==2e-4:
        keep=(dc,x)
dc,x = keep
disp={g:float(v) for g,v in zip(gens.gen_id,x)}
json.dump({"value":dc,"dispatch":disp},open('answer.json','w'),indent=1)
a=json.load(open('answer.json'))
print('final', a['value'], len(a['dispatch']), sum(a['dispatch'].values())-load_bus.sum())
