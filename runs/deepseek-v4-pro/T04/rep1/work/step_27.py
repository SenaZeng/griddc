import pandapower as pp, pandas as pd, json
with open('dispatch_candidate.json') as f: dispatch=json.load(f)
d=202.3636509548267
gen_df=pd.read_csv('generators.csv')
limits_df=pd.read_csv('limits.csv')
normal=dict(zip(limits_df['branch_id'], limits_df['normal_mw']))
emerg=dict(zip(limits_df['branch_id'], limits_df['emergency_mw']))
net=pp.from_json('network.json')
for i,row in net.gen.iterrows():
    net.gen.at[i,'min_p_mw']=0; net.gen.at[i,'p_mw']=dispatch[f'gen_{i}']
for i,row in net.sgen.iterrows():
    net.sgen.at[i,'min_p_mw']=0; net.sgen.at[i,'p_mw']=dispatch[f'sgen_{i}']
net.ext_grid['min_p_mw']=0
pp.create_load(net,bus=1,p_mw=d,q_mvar=0)
pp.rundcpp(net,check_connectivity=False)
print('Base max ratios')
rows=[]
for i,row in net.res_line.iterrows():
    f=abs(row['p_from_mw']); lim=normal[f'line_{i}']; rows.append((f/lim, f'line_{i}', f, lim))
for i,row in net.res_trafo.iterrows():
    f=abs(row['p_hv_mw']); lim=normal[f'trafo_{i}']; rows.append((f/lim, f'trafo_{i}', f, lim))
for r in sorted(rows, reverse=True)[:10]: print(r)
# N-1 max ratios for each case
import networkx as nx
orig=[]
for i in net.line.index: orig.append(('line',i,int(net.line.at[i,'from_bus']),int(net.line.at[i,'to_bus'])))
for i in net.trafo.index: orig.append(('trafo',i,int(net.trafo.at[i,'hv_bus']),int(net.trafo.at[i,'lv_bus'])))
G=nx.MultiGraph(); 
for idx,(typ,i,f,t) in enumerate(orig): G.add_edge(f,t,key=idx)
skip=set()
for idx,(typ,i,f,t) in enumerate(orig):
    Gc=nx.MultiGraph(); Gc.add_nodes_from(G.nodes())
    for j,(typj,ij,fj,tj) in enumerate(orig):
        if j!=idx: Gc.add_edge(fj,tj,key=j)
    if not nx.is_connected(Gc): skip.add(idx)
max_ratios=[]
for idx,(typ,i,f,t) in enumerate(orig):
    if idx in skip: continue
    net=pp.from_json('network.json')
    for ii,row in net.gen.iterrows(): net.gen.at[ii,'min_p_mw']=0; net.gen.at[ii,'p_mw']=dispatch[f'gen_{ii}']
    for ii,row in net.sgen.iterrows(): net.sgen.at[ii,'min_p_mw']=0; net.sgen.at[ii,'p_mw']=dispatch[f'sgen_{ii}']
    net.ext_grid['min_p_mw']=0
    pp.create_load(net,bus=1,p_mw=d,q_mvar=0)
    if typ=='line': net.line.at[i,'in_service']=False
    else: net.trafo.at[i,'in_service']=False
    pp.rundcpp(net,check_connectivity=False)
    local_max=(0,None)
    for ii,row in net.res_line.iterrows():
        if not net.line.at[ii,'in_service']: continue
        fval=abs(row['p_from_mw']); lim=emerg[f'line_{ii}']; ratio=fval/lim
        if ratio>local_max[0]: local_max=(ratio, f'line_{ii}')
    for ii,row in net.res_trafo.iterrows():
        if not net.trafo.at[ii,'in_service']: continue
        fval=abs(row['p_hv_mw']); lim=emerg[f'trafo_{ii}']; ratio=fval/lim
        if ratio>local_max[0]: local_max=(ratio, f'trafo_{ii}')
    max_ratios.append((local_max[0], local_max[1], 'outage '+orig[idx][0]+'_'+str(orig[idx][1])))
for r in sorted(max_ratios, reverse=True)[:15]: print(r)
