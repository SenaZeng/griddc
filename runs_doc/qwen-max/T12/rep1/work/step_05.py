import pandapower as pp, pandas as pd, numpy as np, networkx as nx, copy

orig = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv')['h'].values
P=157.3; T=len(prof)
total_cap = gens['p_max_mw'].sum()
load_bus = np.zeros(len(orig.bus))
for idx,row in orig.load.iterrows():
    if row.in_service: load_bus[int(row.bus)] += row.p_mw
F0 = load_bus.sum()

def run_case(f,p,outage=None):
    n = copy.deepcopy(orig)
    n.load['p_mw'] = orig.load['p_mw']*f
    if p!=0: pp.create_load(n,bus=7,p_mw=p)
    L = F0*f+p
    for idx in n.gen.index:
        c = gens.loc[gens.gen_id==f'gen_{idx}','p_max_mw'].values[0]
        n.gen.at[idx,'p_mw']=c/total_cap*L
    for idx in n.sgen.index:
        c = gens.loc[gens.gen_id==f'sgen_{idx}','p_max_mw'].values[0]
        n.sgen.at[idx,'p_mw']=c/total_cap*L
    if outage is not None:
        k,i = outage; n[k].at[i,'in_service']=False
    pp.rundcpp(n)
    return np.concatenate([n.res_line['p_from_mw'].values, n.res_trafo['p_hv_mw'].values])

def connected(outage):
    G=nx.Graph(); G.add_nodes_from(orig.bus.index)
    for idx,row in orig.line.iterrows():
        if row.in_service and outage!=('line',idx): G.add_edge(int(row.from_bus),int(row.to_bus))
    for idx,row in orig.trafo.iterrows():
        if row.in_service and outage!=('trafo',idx): G.add_edge(int(row.hv_bus),int(row.lv_bus))
    return nx.is_connected(G)

u0=run_case(1,0); v0=run_case(0,1)
# verify superposition
chk = run_case(0.8, 120.0)
print('superposition err base:', np.nanmax(np.abs(chk-(0.8*u0+120*v0))))

outages=[]
for bid in limits.branch_id:
    k,i=bid.split('_'); outages.append((k,int(i)))
valid=[]; U=[]; V=[]
for ot in outages:
    if not connected(ot):
        print('skip islanding:',ot); continue
    a=run_case(1,0,ot); b=run_case(0,1,ot)
    c=run_case(0.7,90.0,ot)
    err=np.nanmax(np.abs(c-(0.7*a+90*b)))
    assert err<1e-6, (ot,err)
    valid.append(f'{ot[0]}_{ot[1]}'); U.append(a); V.append(b)
print('valid contingencies:',len(valid))
np.savez('affine.npz',u_base=u0,v_base=v0,u_cont=np.array(U),v_cont=np.array(V),valid=np.array(valid),prof=prof)
print('done')