import pandapower as pp, pandas as pd, numpy as np, networkx as nx, json, math

gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
S = gens.p_max_mw.sum()
print('S', S, 'n gens', len(gens))
print(gens.groupby(gens.gen_id.str.split('_').str[0]).p_max_mw.sum())

base = pp.from_json('network.json')
print('net gen rows', len(base.gen), len(base.sgen), len(base.ext_grid))
# check mapping bus match
for df, key in [(base.gen,'gen'),(base.sgen,'sgen'),(base.ext_grid,'ext_grid')]:
    sub=gens[gens.gen_id.str.startswith(key+'_')].reset_index(drop=True)
    print(key, len(df), len(sub), (df.bus.values==sub.bus.values).all(), (df.max_p_mw.values==sub.p_max_mw.values).all() if key!='ext_grid' else (df.max_p_mw.values==sub.p_max_mw.values).all())

DC_BUS=13
def setup_net(x):
    net=pp.from_json('network.json')
    T=net.load.p_mw.sum()+x
    scale=T/S
    # gen and sgen all included; ext grid is slack residual
    for i,row in gens.iterrows():
        if row.gen_id.startswith('gen_'):
            idx=int(row.gen_id.split('_')[1])
            net.gen.at[idx,'p_mw']=row.p_max_mw*scale
        elif row.gen_id.startswith('sgen_'):
            idx=int(row.gen_id.split('_')[1])
            net.sgen.at[idx,'p_mw']=row.p_max_mw*scale
        elif row.gen_id.startswith('ext_grid_'):
            pass
    # add dc load to existing bus13 loads
    mask=net.load.bus==DC_BUS
    assert mask.sum()==1
    net.load.loc[mask,'p_mw']=net.load.loc[mask,'p_mw'].values[0]+x
    return net

def flows_for(x, outage=None):
    net=setup_net(x)
    if outage is not None:
        typ, idx = outage
        if typ=='line':
            net.line.at[idx,'in_service']=False
        else:
            net.trafo.at[idx,'in_service']=False
    pp.rundcpp(net)
    d={}
    for i in range(len(net.line)):
        if bool(net.line.at[i,'in_service']):
            d[('line',i)]=float(net.res_line.at[i,'p_from_mw'])
        else:
            d[('line',i)]=np.nan
    for i in range(len(net.trafo)):
        if bool(net.trafo.at[i,'in_service']):
            d[('trafo',i)]=float(net.res_trafo.at[i,'p_hv_mw'])
        else:
            d[('trafo',i)]=np.nan
    return d, net

def connected_without(outage):
    net=pp.from_json('network.json')
    typ,idx=outage
    G=nx.Graph(); G.add_nodes_from(net.bus.index)
    for i,r in net.line.iterrows():
        if typ=='line' and i==idx: continue
        G.add_edge(int(r.from_bus), int(r.to_bus))
    for i,r in net.trafo.iterrows():
        if typ=='trafo' and i==idx: continue
        G.add_edge(int(r.hv_bus), int(r.lv_bus))
    return nx.is_connected(G), nx.number_connected_components(G)

branches=[]
for i in range(len(base.line)): branches.append(('line',i))
for i in range(len(base.trafo)): branches.append(('trafo',i))
print('branches',len(branches))

# limits dict, update line_17
lim={}
for _,r in limits.iterrows():
    typ,idx=r.branch_id.split('_'); lim[(typ,int(idx))]=(float(r.normal_mw),float(r.emergency_mw))
lim[('line',17)]=(460.121,552.145)

# verify dispatch output ext grid rule at x=0,1
for x in [0.0,1.0]:
    f0,net0=flows_for(x)
    T=net0.load.p_mw.sum()
    print('x',x,'T',T,'sum p non-slack',net0.res_gen.p_mw.sum()+net0.res_sgen.p_mw.sum(),'ext',net0.res_ext_grid.p_mw.values,'expected ext',197*T/S)
    print('sum gen total',net0.res_gen.p_mw.sum()+net0.res_sgen.p_mw.sum()+net0.res_ext_grid.p_mw.sum(),'load',T)

# Get all scenarios
scenarios=[('normal',None,0)]
for b in branches:
    conn,ncomp=connected_without(b)
    if conn:
        scenarios.append(('out_'+b[0]+'_'+str(b[1]), b, 1))
    else:
        print('skip disconnected',b,ncomp)
print('scenarios considered',len(scenarios))

allcons=[]
for name,outage,kind in scenarios:
    f0,_=flows_for(0.0,outage)
    f1,_=flows_for(1.0,outage)
    for b in branches:
        if outage is not None and b==outage: continue
        a=f0[b]; bb=f1[b]-a
        limit=lim[b][0] if kind==0 else lim[b][1]
        allcons.append((limit,a,bb,name,b))
    # print max violations at x=0 perhaps

# compute upper/lower bounds
xmax=float('inf'); xmin=0.0; binding=[]
feasible=True
for limit,a,b,name,br in allcons:
    tol=1e-8
    if abs(b)<1e-10:
        if abs(a)>limit+1e-7:
            feasible=False
            print('infeasible b0',name,br,a,limit)
    else:
        up1=(limit-a)/b   # from a+bx <= limit
        lo1=(-limit-a)/b  # from a+bx >= -limit
        lo,up=sorted([up1,lo1])
        xmin=max(xmin,lo); 
        if up<xmax:
            xmax=up; # don't immediately take binding list
# list top bounds
bounds=[]
for limit,a,b,name,br in allcons:
    if abs(b)<1e-10: continue
    up=min((limit-a)/b,(-limit-a)/b)
    lo=max((limit-a)/b,(-limit-a)/b)
    bounds.append((up,lo,limit,a,b,name,br))
bounds.sort(key=lambda z:z[0])
print('feasible before xmin?',feasible,'xmin',xmin,'xmax',xmax)
print('top 30 upper bounds:')
for z in bounds[:30]:
    print('up=%.9f lo=%.4f limit=%.3f a=%.6f b=%.9f %s %s'%(z[0],z[1],z[2],z[3],z[4],z[5],z[6]))
# validate x at xmax and slightly
for x in [0, xmax*0.999, xmax, xmax+1e-6]:
    maxratio=0; worst=None
    for name,outage,kind in scenarios:
        f,_=flows_for(x,outage)
        for b in branches:
            if outage is not None and b==outage: continue
            limit=lim[b][0] if kind==0 else lim[b][1]
            ratio=abs(f[b])/limit
            if ratio>maxratio:
                maxratio=ratio; worst=(name,b,f[b],limit)
    print('x',x,'maxratio',maxratio,'worst',worst)
