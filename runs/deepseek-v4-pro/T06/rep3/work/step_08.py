import pandapower as pp, pandas as pd, numpy as np, networkx as nx, copy, warnings, json, sys, time
warnings.filterwarnings('ignore')

t0=time.time()
net=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv')
limits_df=pd.read_csv('limits.csv')
P_bg=float(net.load.p_mw.sum())
G_total=float(gen_df.p_max_mw.sum())
bus_dc=13
delta=100.0

# Modify limits for line_17
limits_df.loc[limits_df.branch_id=='line_17','normal_mw']=460.121
limits_df.loc[limits_df.branch_id=='line_17','emergency_mw']=552.145

# branch list
branches=[]
for _,row in limits_df.iterrows():
    bid=row.branch_id
    if bid.startswith('line_'):
        el='line'; idx=int(bid.split('_')[1])
    elif bid.startswith('trafo_'):
        el='trafo'; idx=int(bid.split('_')[1])
    else:
        raise ValueError(bid)
    branches.append((bid, el, idx, int(row.from_bus), int(row.to_bus), float(row.normal_mw), float(row.emergency_mw)))

# prepare base net: original ext_grid out of service, dummy slack at bus16, gen for ext_grid_0
net.ext_grid.at[0,'in_service']=False
pp.create_ext_grid(net, bus=16, vm_pu=1.0, p_mw=0.0, min_p_mw=-1e9, max_p_mw=1e9, name='dummy_slack')
pp.create_gen(net, bus=12, p_mw=0.0, max_p_mw=197.0, min_p_mw=0.0, name='ext_grid_as_gen')
orig_load=net.load.p_mw.copy()
# Store original p_mw? We'll reset from orig_load.

def set_scenario(n, x):
    ratio=(P_bg+x)/G_total
    # gen rows
    for _,row in gen_df.iterrows():
        gid=row.gen_id
        if gid.startswith('gen_'):
            idx=int(gid.split('_')[1])
            n.gen.at[idx,'p_mw']=float(row.p_max_mw)*ratio
        elif gid.startswith('sgen_'):
            idx=int(gid.split('_')[1])
            n.sgen.at[idx,'p_mw']=float(row.p_max_mw)*ratio
        elif gid.startswith('ext_grid_'):
            n.gen.loc[n.gen.name=='ext_grid_as_gen','p_mw']=float(row.p_max_mw)*ratio
        else:
            raise ValueError(gid)
    # loads
    n.load['p_mw']=orig_load.copy()
    mask=(n.load.bus==bus_dc)
    n.load.loc[mask,'p_mw'] += x
    return n

def run_case(x, out_branch=None):
    n=copy.deepcopy(net)
    set_scenario(n,x)
    if out_branch is not None:
        el,idx=out_branch
        if el=='line':
            n.line.at[idx,'in_service']=False
        else:
            n.trafo.at[idx,'in_service']=False
    pp.rundcpp(n, check_connectivity=False, init='dc')
    return n

def get_flow(n, el, idx):
    if el=='line':
        return float(n.res_line.at[idx,'p_from_mw'])
    else:
        return float(n.res_trafo.at[idx,'p_hv_mw'])

# connectivity check function
def connected_after(out_branch):
    G=nx.Graph()
    G.add_nodes_from(range(len(net.bus)))
    for bid,el,idx,fb,tb,norm,emer in branches:
        if (el,idx)==out_branch:
            continue
        G.add_edge(fb,tb)
    return nx.is_connected(G)

# normal cases
n0=run_case(0.0)
n1=run_case(delta)
# check balance
print('balance check normal x0', n0.gen.p_mw.sum()+n0.sgen.p_mw.sum()-n0.load.p_mw.sum(), 'slack', n0.res_ext_grid.p_mw.values)
print('balance check normal x100', n1.gen.p_mw.sum()+n1.sgen.p_mw.sum()-n1.load.p_mw.sum(), 'slack', n1.res_ext_grid.p_mw.values)

# Compute constraints
upper_bounds=[]
violations=[]
all_constraints=[]

# normal
for bid,el,idx,fb,tb,norm,emer in branches:
    f0=get_flow(n0,el,idx)
    f1=get_flow(n1,el,idx)
    s=(f1-f0)/delta
    # abs(f0+s*x) <= norm
    for sign,lim_name in [(1,'normal')]:
        pass
    # upper from + side
    if s > 1e-9:
        ub=(norm - f0)/s
    elif s < -1e-9:
        ub=(-norm - f0)/s
    else:
        ub=np.inf
    if ub < -1e-9:
        violations.append(('normal',bid,'upper negative',f0,s,norm))
    all_constraints.append(('normal','none',bid,f0,s,norm,ub))
    upper_bounds.append(ub)

# N-1
n1_cases={}
skipped=[]
for bid,el,idx,fb,tb,norm,emer in branches:
    out=(el,idx)
    if not connected_after(out):
        skipped.append(bid)
        continue
    c0=run_case(0.0,out)
    c1=run_case(delta,out)
    n1_cases[bid]=(c0,c1)
    # constraints for remaining branches
    for b2,el2,idx2,fb2,tb2,norm2,emer2 in branches:
        if (el2,idx2)==out:
            continue
        f0=get_flow(c0,el2,idx2)
        f1=get_flow(c1,el2,idx2)
        s=(f1-f0)/delta
        # emergency limit (modified)
        if s > 1e-9:
            ub=(emer2 - f0)/s
        elif s < -1e-9:
            ub=(-emer2 - f0)/s
        else:
            ub=np.inf
        all_constraints.append(('n-1',bid,b2,f0,s,emer2,ub))
        upper_bounds.append(ub)
        if ub < -1e-9:
            violations.append(('n-1',bid,b2,'upper negative',f0,s,emer2))

print('skipped contingencies:', skipped)
print('num constraints', len(all_constraints))
finite_ubs=[ub for ub in upper_bounds if np.isfinite(ub)]
print('min finite ub', min(finite_ubs) if finite_ubs else None)
# find constraints with ub near min
minub=min(finite_ubs)
print('limiting constraints:')
for c in all_constraints:
    if np.isfinite(c[-1]) and abs(c[-1]-minub)<1e-6:
        print(c)
print('violations count', len(violations))
for v in violations[:20]: print('VIOL', v)
print('elapsed', time.time()-t0)
