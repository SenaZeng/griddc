code = r'''
import pandapower as pp, pandas as pd, numpy as np, networkx as nx, warnings
warnings.filterwarnings('ignore')
net = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv'); lim_df=pd.read_csv('limits.csv')
branches=[('line',i) for i in net.line.index]+[('trafo',i) for i in net.trafo.index]
# find islanding outage
for out in branches:
    G=nx.Graph(); G.add_nodes_from(net.bus.index)
    for t,i in branches:
        if (t,i)==out: continue
        if t=='line': G.add_edge(net.line.at[i,'from_bus'],net.line.at[i,'to_bus'])
        else: G.add_edge(net.trafo.at[i,'hv_bus'],net.trafo.at[i,'lv_bus'])
    if not nx.is_connected(G):
        print('islanding outage:', out, sorted(nx.connected_components(G), key=len))

# independent DC model
SB=net.sn_mva
nbus=len(net.bus)
slack=[int(x) for x in net.ext_grid.bus]
B=np.zeros((nbus,nbus)); Bf=[]
idx=[k for k in net.bus.index]
pos={b:i for i,b in enumerate(idx)}
br_info=[]
for t,i in branches:
    if t=='line':
        r=net.line.loc[i]; fb,tb=r.from_bus,r.to_bus
        zb=net.bus.at[fb,'vn_kv']**2/SB
        xpu=r.x_ohm_per_km*r.length_km/zb
    else:
        r=net.trafo.loc[i]; fb,tb=r.hv_bus,r.lv_bus
        xpu=r.vk_percent/100*SB/r.sn_mva
    b=1.0/xpu
    f,tb_=pos[fb],pos[tb]
    for (a_,c_) in [(f,tb_),(tb_,f)]:
        B[a_,a_]+=b; B[a_,c_]-=b
    br_info.append((t,i,f,tb_,b))
mask=[i for i in range(nbus) if i not in [pos[s] for s in slack]]
Bs=B[np.ix_(mask,mask)]
def solve(inj):
    # inj dict bus->MW
    P=np.zeros(nbus)
    for b_,v in inj.items(): P[pos[b_]]+=v
    P=P/SB
    th=np.zeros(nbus)
    th[mask]=np.linalg.solve(Bs, P[mask])
    flows={}
    for t,i,f,tb_,b in br_info:
        flows[(t,i)]=b*(th[f]-th[tb_])*SB
    return flows
BG=net.load.p_mw.sum(); Ptot=gen_df.p_max_mw.sum()
def inj_for(dc):
    P=BG+dc
    d={}
    for _,row in gen_df.iterrows():
        k,ix=row.gen_id.rsplit('_',1)
        if k=='ext_grid': continue
        d[int(row.bus)]=d.get(int(row.bus),0)+row.p_max_mw*P/Ptot
    for _,r in net.load.iterrows():
        d[int(r.bus)]=d.get(int(r.bus),0)-r.p_mw
    d[13]=d.get(13,0)-dc
    return d
for dc in [0,100,257.41025]:
    f=solve(inj_for(dc))
    print(dc, f[('line',9)], f[('line',13)], f[('line',17)])
'''
open('step_g.py','w').write(code)
exec(compile(code,'s','exec'))
