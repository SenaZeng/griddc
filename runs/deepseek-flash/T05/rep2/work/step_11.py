import pandapower as pp, pandas as pd, numpy as np, pickle
g=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
fund=pp.from_json('network.json'); nb=len(fund.bus)
Pload=fund.load.p_mw.sum(); Pmax=g.p_max_mw.sum()
pmax_bus=np.zeros(nb); load_bus=np.zeros(nb)
for _,r in g.iterrows(): pmax_bus[int(r.bus)]+=r.p_max_mw
for _,r in fund.load.iterrows(): load_bus[int(r.bus)]+=r.p_mw
def make_net(slack_bus=0,out=None):
    m=pp.from_json('network.json')
    m.load['p_mw']=0.0; m.load['q_mvar']=0.0
    m.sgen['p_mw']=0.0; m.sgen['q_mvar']=0.0
    m.gen['in_service']=False; m.shunt['in_service']=False
    m.ext_grid['bus']=slack_bus
    if out is not None:
        if out.startswith('line_'): m.line.loc[int(out[5:]),'in_service']=False
        else: m.trafo.loc[int(out[6:]),'in_service']=False
    return m
def flows(D,out=None,slack_bus=0):
    inj=pmax_bus/Pmax*(Pload+D)-load_bus
    m=make_net(slack_bus,out)
    for b in range(nb):
        if abs(inj[b])>1e-12: pp.create_sgen(m,b,p_mw=float(inj[b]),q_mvar=0.0)
    pp.rundcpp(m)
    f={}
    for i in m.line.index: f[f'line_{i}']=m.res_line.loc[i,'p_from_mw']
    for i in m.trafo.index: f[f'trafo_{i}']=m.res_trafo.loc[i,'p_hv_mw']
    return f
data,Dmax=pickle.load(open('data.pkl','rb'))
print('Dmax',Dmax)
# linearity check
for out in [None,'line_7','line_1']:
    f_half=flows(Dmax/2,out); f_full=flows(Dmax,out)
    f1=flows(0.0,out)
    err=max(abs((f_half[k]-f1[k])*2-(f_full[k]-f1[k])) for k in f1)
    print(out,'linearity err',err, 'slack diff', max(abs(f_full[k]-flows(Dmax,out,slack_bus=5)[k]) for k in f1))
# ratios at Dmax direct
norm=dict(zip(lim.branch_id,lim.normal_mw)); emer=dict(zip(lim.branch_id,lim.emergency_mw))
branches=[f'line_{i}' for i in fund.line.index]+[f'trafo_{i}' for i in fund.trafo.index]
res=[]
for out in [None]+branches:
    try: f=flows(Dmax,out)
    except Exception as e: res.append((None,'xor',out)); continue
    L=norm if out is None else emer
    for br in branches:
        if br==out: continue
        res.append((abs(f[br])/L[br],br,out))
res=[r for r in res if r[0] is not None]
res.sort(reverse=True)
print(res[:6])
print('gen ratio',(Pload+Dmax)/Pmax)
