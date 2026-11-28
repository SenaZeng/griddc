import pandapower as pp, numpy as np, pandas as pd, json, networkx as nx
net0 = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lims = pd.read_csv('limits.csv')
nb = len(net0.bus)
pmax = {b:0.0 for b in range(nb)}
for r in gens.itertuples(): pmax[r.bus]=pmax.get(r.bus,0)+r.p_max_mw
tot=sum(gens.p_max_mw); ratio=np.array([pmax[b]/tot for b in range(nb)])
lbase=np.zeros(nb)
for r in net0.load.itertuples(): lbase[r.bus]+=r.p_mw
L=lbase.sum()

branches=[('line',i) for i in net0.line.index]+[('trafo',i) for i in net0.trafo.index]
G=nx.Graph()
for k,i in enumerate(net0.line.index): G.add_edge(net0.line.at[i,'from_bus'],net0.line.at[i,'to_bus'])
for i in net0.trafo.index: G.add_edge(net0.trafo.at[i,'hv_bus'],net0.trafo.at[i,'lv_bus'])

def flows(x,out=None):
    net=pp.from_json('network.json')
    net.load['p_mw']=0.0; net.gen['p_mw']=0.0; net.sgen['p_mw']=0.0
    for b,v in enumerate(x):
        if abs(v)>1e-12: pp.create_sgen(net,b,p_mw=float(v),q_mvar=0.0)
    if out is not None:
        kind,idx=out
        if kind=='line': net.line.at[idx,'in_service']=False
        else: net.trafo.at[idx,'in_service']=False
    pp.rundcpp(net)
    f=[]
    for i in net.line.index: f.append(net.res_line.at[i,'p_from_mw'] if net.line.at[i,'in_service'] else np.nan)
    for i in net.trafo.index: f.append(net.res_trafo.at[i,'p_hv_mw'] if net.trafo.at[i,'in_service'] else np.nan)
    return np.array(f,float)

xA=ratio*L-lbase; xB=ratio*(L+1)-lbase-np.eye(nb)[7]
alpha={}; beta={}
alpha['base']=flows(xA); beta['base']=flows(xB)-flows(xA)
islanded=[]
states={}
for k,(kind,idx) in enumerate(branches):
    fb = net0.line.at[idx,'from_bus'] if kind=='line' else net0.trafo.at[idx,'hv_bus']
    tb = net0.line.at[idx,'to_bus'] if kind=='line' else net0.trafo.at[idx,'lv_bus']
    G2=G.copy()
    if G2.number_of_edges(fb,tb)<=1:
        G2.remove_edge(fb,tb)
    else:
        pass # parallel edge removal: multi-edge handling -> rebuild
    # rebuild as multigraph to handle parallel lines
    GM=nx.MultiGraph()
    for i in net0.line.index:
        if kind=='line' and i==idx: continue
        GM.add_edge(net0.line.at[i,'from_bus'],net0.line.at[i,'to_bus'])
    for i in net0.trafo.index:
        if kind=='trafo' and i==idx: continue
        GM.add_edge(net0.trafo.at[i,'hv_bus'],net0.trafo.at[i,'lv_bus'])
    conn = nx.is_connected(GM)
    if not conn:
        islanded.append(f'{kind}_{idx}'); continue
    a=flows(xA,(kind,idx)); b=flows(xB,(kind,idx))
    alpha[f'{kind}_{idx}']=a; beta[f'{kind}_{idx}']=b-a
print('islanded:',islanded)
np.savez('coef.npz', **{f'a_{k}':v for k,v in alpha.items()}, **{f'b_{k}':v for k,v in beta.items()})
print(json.dumps(list(alpha.keys())))