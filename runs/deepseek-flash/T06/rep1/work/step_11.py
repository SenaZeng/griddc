import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, math
# Rebuild data quickly (from previous script logic)
gens=pd.read_csv('generators.csv'); limits=pd.read_csv('limits.csv'); S=gens.p_max_mw.sum(); base=pp.from_json('network.json'); DC_BUS=13
lim={}
for _,r in limits.iterrows():
    typ,idx=r.branch_id.split('_'); lim[(typ,int(idx))]=(float(r.normal_mw),float(r.emergency_mw))
lim[('line',17)]=(460.121,552.145)
branches=[('line',i) for i in range(len(base.line))]+[('trafo',i) for i in range(len(base.trafo))]
def setup_net(x):
    net=pp.from_json('network.json'); T=net.load.p_mw.sum()+x; scale=T/S
    for _,row in gens.iterrows():
        if row.gen_id.startswith('gen_'):
            net.gen.at[int(row.gen_id.split('_')[1]),'p_mw']=row.p_max_mw*scale
        elif row.gen_id.startswith('sgen_'):
            net.sgen.at[int(row.gen_id.split('_')[1]),'p_mw']=row.p_max_mw*scale
    mask=net.load.bus==DC_BUS; net.load.loc[mask,'p_mw']=net.load.loc[mask,'p_mw'].values[0]+x
    return net
def flows_for(x,outage=None):
    net=setup_net(x)
    if outage:
        typ,idx=outage
        (net.line if typ=='line' else net.trafo).at[idx,'in_service']=False
    pp.rundcpp(net)
    d={}
    for i in range(len(net.line)):
        d[('line',i)]=float(net.res_line.at[i,'p_from_mw']) if net.line.at[i,'in_service'] else np.nan
    for i in range(len(net.trafo)):
        d[('trafo',i)]=float(net.res_trafo.at[i,'p_hv_mw']) if net.trafo.at[i,'in_service'] else np.nan
    return d,net
def connected_without(outage):
    net=pp.from_json('network.json'); typ,idx=outage; G=nx.Graph(); G.add_nodes_from(net.bus.index)
    for i,r in net.line.iterrows():
        if typ=='line' and i==idx: continue
        G.add_edge(int(r.from_bus),int(r.to_bus))
    for i,r in net.trafo.iterrows():
        if typ=='trafo' and i==idx: continue
        G.add_edge(int(r.hv_bus),int(r.lv_bus))
    return nx.is_connected(G)
scenarios=[('normal',None,0)]
for b in branches:
    if connected_without(b): scenarios.append(('out_'+b[0]+'_'+str(b[1]),b,1))
# cache f0/f1
cache={}
for name,outage,kind in scenarios:
    cache[name]=(flows_for(0,outage)[0],flows_for(1,outage)[0])
cons=[]
for name,outage,kind in scenarios:
    f0,f1=cache[name]
    for b in branches:
        if outage is not None and b==outage: continue
        a=f0[b]; bb=f1[b]-a; limit=lim[b][kind]
        lo=min((limit-a)/bb,(-limit-a)/bb) if abs(bb)>1e-12 else -np.inf
        up=max((limit-a)/bb,(-limit-a)/bb) if abs(bb)>1e-12 else np.inf
        if abs(bb)<=1e-12:
            if abs(a)>limit: print('B0 violation',name,b,a,limit)
        else:
            cons.append((up,lo,name,b,kind,limit,a,bb))
xmax=min([c[0] for c in cons if c[0]>=0] + [np.inf])
xmin=max([0]+[c[1] for c in cons if c[1]<=xmax])
print('x range intersect from',xmin,'to',xmax)
print('\nConstraints with upper bound < 1000, sorted:')
for c in sorted([c for c in cons if c[0]<1000], key=lambda z:z[0]):
    print('up=%12.6f lo=%12.3f %-18s %-9s kind=%d lim=%8.3f a=%10.4f b=%+.8f'%c)
print('\nNear xmax, ratios at xmax:')
rows=[]
for name,outage,kind in scenarios:
    f0,f1=cache[name]
    f=[f0[b]+(f1[b]-f0[b])*xmax for b in branches]
    for b,val in zip(branches,f):
        if outage is not None and b==outage: continue
        ratio=abs(val)/lim[b][kind]
        if ratio>0.95: rows.append((ratio,abs(val),name,b,kind,val,lim[b][kind]))
for z in sorted(rows, reverse=True)[:30]: print('ratio=%.9f abs=%9.4f %-18s %-9s kind=%d val=%10.4f lim=%8.3f'%z)
# line 17 flows across scenarios at xmax
print('\nline17 at xmax:')
for name,outage,kind in scenarios:
    if outage==('line',17): continue
    f0,f1=cache[name]; val=f0[('line',17)]+(f1[('line',17)]-f0[('line',17)])*xmax
    print(name, val, 'limit',lim[('line',17)][kind])
