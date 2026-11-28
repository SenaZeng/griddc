import pandapower as pp, numpy as np, pandas as pd, copy, networkx as nx, json, warnings, time
from scipy.optimize import linprog
warnings.filterwarnings('ignore')
np.set_printoptions(suppress=True)

net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
load_profile=pd.read_csv('load_profile.csv')
h=float(load_profile.loc[0,'h']) if len(load_profile)>0 else 1.0

# aggregate load per bus (h=1)
loads=net.load.groupby('bus').p_mw.sum().reindex(range(net.bus.shape[0]), fill_value=0).values * h
total_load=loads.sum()
n_bus=net.bus.shape[0]
n_gen=len(gens)
n_branch=len(limits)
slack_bus=int(net.ext_grid.bus.iloc[0])
data_bus=1  # from task

# Original branch info: line then trafo (must match limits.csv)
branch_from=[]; branch_to=[]
for idx in net.line.index:
    branch_from.append(int(net.line.at[idx,'from_bus'])); branch_to.append(int(net.line.at[idx,'to_bus']))
for idx in net.trafo.index:
    branch_from.append(int(net.trafo.at[idx,'hv_bus'])); branch_to.append(int(net.trafo.at[idx,'lv_bus']))
branch_from=np.array(branch_from); branch_to=np.array(branch_to)
print('n_branch', n_branch, 'n_bus', n_bus, 'n_gen', n_gen)
print('limits branches', limits.branch_id.tolist()[:5], limits.branch_id.tolist()[-5:])
# verify limits from/to match net
lf=limits.from_bus.values; lt=limits.to_bus.values
print('from match', np.allclose(lf, branch_from), 'to match', np.allclose(lt, branch_to))

def set_branch_out(netx, m, in_service):
    if m < len(netx.line):
        netx.line.loc[m, 'in_service'] = in_service
    else:
        netx.trafo.loc[m - len(netx.line), 'in_service'] = in_service

def connected_after_outage(m):
    G=nx.Graph()
    G.add_nodes_from(range(n_bus))
    for b in range(n_branch):
        if b==m: continue
        G.add_edge(branch_from[b], branch_to[b])
    return nx.is_connected(G)

def compute_ptdf_scenario(m_out=None):
    netc=copy.deepcopy(net)
    if m_out is not None:
        set_branch_out(netc, m_out, False)
    pp.rundcpp(netc, check_connectivity=False, init='flat')
    Bbus=netc._ppc['internal']['Bbus'].toarray()
    Bf=netc._ppc['internal']['Bf'].toarray()
    Pbusinj=np.asarray(netc._ppc['internal']['Pbusinj']).flatten()
    Pfinj=np.asarray(netc._ppc['internal']['Pfinj']).flatten()
    ref=slack_bus
    non=[i for i in range(n_bus) if i!=ref]
    Bred=Bbus[np.ix_(non,non)]
    Bf_red=Bf[:, non]
    # PTDF_red = Bf_red @ inv(Bred); Bred symmetric
    PTDF_red=np.linalg.solve(Bred, Bf_red.T).T
    PTDF=np.zeros((Bf.shape[0], n_bus))
    PTDF[:, non]=PTDF_red
    f0 = 100.0*(Pfinj - PTDF_red @ Pbusinj[non])
    # map ppc rows to original branch ids
    row_branch_ids=[]
    for idx in netc.line.index:
        if netc.line.loc[idx,'in_service']:
            row_branch_ids.append(int(idx))
    for idx in netc.trafo.index:
        if netc.trafo.loc[idx,'in_service']:
            row_branch_ids.append(33+int(idx))
    row_branch_ids=np.array(row_branch_ids)
    # full arrays indexed by original branch num; NaN for out
    PTDF_full=np.full((n_branch, n_bus), np.nan)
    f0_full=np.full(n_branch, np.nan)
    for r,k in enumerate(row_branch_ids):
        PTDF_full[k,:]=PTDF[r,:]
        f0_full[k]=f0[r]
    return PTDF_full, f0_full, row_branch_ids

t0=time.time()
PTDF_base, f0_base, rows_base = compute_ptdf_scenario(None)
print('base rows', rows_base, 'any nan', np.isnan(PTDF_base).any(), 'f0 max', np.max(np.abs(f0_base)))
# Build LP arrays
# Variables: g0..g_{n_gen-1}, x
n_var=n_gen+1
ix_x=n_gen
gen_bus=gens.bus.values.astype(int)
pmax=gens.p_max_mw.values.astype(float)

# equality: sum g - x = total_load
A_eq=np.zeros((1,n_var)); A_eq[0,:n_gen]=1.0; A_eq[0,ix_x]=-1.0
b_eq=np.array([total_load])

# bounds
bounds=[(0, pmax[j]) for j in range(n_gen)] + [(0, None)]
c=np.zeros(n_var); c[ix_x]=-1.0

A_ub=[]; b_ub=[]
def add_flow_constraints(PTDF_full, f0_full, limits_col, out_branch=None, row_ids=None):
    # PTDF_full indexed original branch, NaN for out-of-service
    L=loads
    for k in range(n_branch):
        if out_branch is not None and k==out_branch:
            continue
        if not np.isfinite(PTDF_full[k,0]):
            continue
        coeff_g=PTDF_full[k, gen_bus]  # length n_gen
        coeff_x=-PTDF_full[k, data_bus]
        const=f0_full[k] - PTDF_full[k,:] @ L
        limit=limits_col[k]
        # f <= limit
        row=np.zeros(n_var); row[:n_gen]=coeff_g; row[ix_x]=coeff_x
        A_ub.append(row.copy()); b_ub.append(limit - const)
        # -f <= limit
        A_ub.append(-row.copy()); b_ub.append(limit + const)

# normal scenario
add_flow_constraints(PTDF_base, f0_base, limits.normal_mw.values)
print('base constraints added', len(A_ub))

# N-1 scenarios
skipped=[]
for m in range(n_branch):
    if not connected_after_outage(m):
        skipped.append(m)
        continue
    PTDF_m, f0_m, rows_m = compute_ptdf_scenario(m)
    add_flow_constraints(PTDF_m, f0_m, limits.emergency_mw.values, out_branch=m)
print('N-1 done, skipped (disconnected):', skipped, 'total A_ub', len(A_ub))

# Solve
res=linprog(c, A_ub=np.array(A_ub), b_ub=np.array(b_ub), A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')
print('linprog success', res.success, res.message)
print('objective', -res.fun, 'x', res.x[ix_x])
print('total gen', res.x[:n_gen].sum(), 'target', total_load+res.x[ix_x])
print('dispatch:', res.x[:n_gen])
print('max gen diff', res.x[:n_gen]-pmax, 'min', res.x[:n_gen])
print('time', time.time()-t0)
# save LP result to npz for validation later
np.savez('lp_result.npz', x=res.x, pmax=pmax, total_load=total_load, success=res.success)
