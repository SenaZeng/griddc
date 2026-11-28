import pandapower as pp
import pandas as pd, numpy as np, networkx as nx, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv').set_index('branch_id')
task = json.load(open('task.json'))
limits.loc[task['branch'], 'normal_mw'] = task['new_limits'][0]
limits.loc[task['branch'], 'emergency_mw'] = task['new_limits'][1]
tot = gens.p_max_mw.sum()
Lbg = net.load.p_mw.sum()
dc_idx = pp.create_load(net, bus=13, p_mw=0.0)

def set_dispatch(pdc):
    L = Lbg + pdc
    for _, r in gens.iterrows():
        p = r.p_max_mw * L / tot
        gid = r.gen_id
        if gid.startswith('sgen'): net.sgen.at[int(gid.split('_')[1]), 'p_mw'] = p
        elif gid.startswith('ext'): net.ext_grid.at[int(gid.split('_')[2]), 'p_mw'] = p
        else: net.gen.at[int(gid.split('_')[1]), 'p_mw'] = p
    net.load.at[dc_idx, 'p_mw'] = pdc

branches = list(limits.index)
def flows():
    pp.rundcpp(net)
    return {b: (net.res_line.at[int(b.split('_')[1]), 'p_from_mw'] if b.startswith('line')
                else net.res_trafo.at[int(b.split('_')[1]), 'p_hv_mw']) for b in branches}

cases = []
set_dispatch(0.0); f0 = flows()
set_dispatch(100.0); f1 = flows()
cases.append(('base', {b:(f0[b],(f1[b]-f0[b])/100) for b in branches}, 'normal_mw'))
skipped=[]
for out in branches:
    et,i = out.split('_'); i=int(i)
    net[et].at[i,'in_service']=False
    G=nx.Graph(); G.add_nodes_from(net.bus.index)
    for j,r in net.line.iterrows():
        if r.in_service: G.add_edge(r.from_bus,r.to_bus)
    for j,r in net.trafo.iterrows():
        if r.in_service: G.add_edge(r.hv_bus,r.lv_bus)
    if nx.is_connected(G):
        set_dispatch(0.0); f0=flows()
        set_dispatch(100.0); f1=flows()
        cases.append((out,{b:(f0[b],(f1[b]-f0[b])/100) for b in branches if b!=out},'emergency_mw'))
    else:
        skipped.append(out)
    net[et].at[i,'in_service']=True
print('skipped (islanding):', skipped)

lo, hi = 0.0, np.inf
uppers=[]
for name,coef,lc in cases:
    for b,(a,s) in coef.items():
        lim=limits.at[b,lc]
        if abs(s)<1e-12:
            assert abs(a)<=lim+1e-9, (name,b,a,lim)
            continue
        if s>0:
            up=(lim-a)/s; low=(-lim-a)/s
        else:
            up=(-lim-a)/s; low=(lim-a)/s
        uppers.append((up,name,b,lc))
        lo=max(lo,low)
uppers.sort()
print('top upper bounds:')
for u in uppers[:8]: print(u)
hi=uppers[0][0]
print('feasible interval:', lo, hi)
assert lo<=hi

# verify by actual runs at hi and hi+eps
for pdc in (hi, hi+0.01):
    set_dispatch(pdc)
    worst=0; worstinfo=None; viol=False
    for name,coef,lc in cases:
        if name!='base':
            et,i=name.split('_'); net[et].at[int(i),'in_service']=False
        fv=flows()
        if name!='base':
            net[et].at[int(i),'in_service']=True
        for b in coef:
            a,s=coef[b]
            assert abs(a+s*pdc-fv[b])<1e-5, ('nonlinear',name,b)
            m=abs(fv[b])-limits.at[b,lc]
            if m>worst: worst=m; worstinfo=(name,b,fv[b],limits.at[b,lc])
            if m>1e-6: viol=True
    print('pdc',pdc,'worst margin',worst,worstinfo,'violation',viol)

ans=round(float(hi),3)
print('ANSWER', ans)
json.dump({'value': ans}, open('answer.json','w'))