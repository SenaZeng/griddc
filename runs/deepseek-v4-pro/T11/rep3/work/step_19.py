import pandapower as pp, numpy as np, copy
net = pp.from_json('network.json')
Ptot = 3405.0
total_bg = 2858.5499999999993
base_load = net.load[['bus','p_mw']].copy()

def prep(h=1.0,q=0.0,outage=None):
    n=copy.deepcopy(net)
    total=total_bg*h+q
    n.load.p_mw=base_load.p_mw.values*h
    for gidx in n.gen.index:
        n.gen.at[gidx,'p_mw']=total*n.gen.at[gidx,'max_p_mw']/Ptot
    for sidx in n.sgen.index:
        n.sgen.at[sidx,'p_mw']=total*n.sgen.at[sidx,'max_p_mw']/Ptot
    for eidx in n.ext_grid.index:
        n.ext_grid.at[eidx,'p_mw']=total*n.ext_grid.at[eidx,'max_p_mw']/Ptot
    if outage is not None:
        typ,idx=outage
        if typ=='line': n.line.at[idx,'in_service']=False
        else: n.trafo.at[idx,'in_service']=False
    if q!=0: pp.create_load(n,6,p_mw=q,q_mvar=0)
    return n,total

for init in [None,'flat','auto']:
    n,t=prep(1.0,152.24530917873005)
    if init is None:
        pp.rundcpp(n, check_connectivity=False)
    else:
        pp.rundcpp(n, check_connectivity=False, init=init)
    print('init', init, 'line_10 p_from', n.res_line.at[10,'p_from_mw'])
    print('line_11?', n.res_line.at[11,'p_from_mw'])
