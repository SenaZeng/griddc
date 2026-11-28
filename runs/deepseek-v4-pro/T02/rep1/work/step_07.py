import pandapower as pp
import pandas as pd
import numpy as np
import copy, json, sys, traceback
from pathlib import Path
import scipy.optimize as opt

# load data
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
limits=pd.read_csv('limits.csv')
load_profile=pd.read_csv('load_profile.csv')
task=json.loads(Path('task.json').read_text())

buses=list(net.bus.index)
n_bus=len(buses)
bus_idx={b:i for i,b in enumerate(buses)}

# total background load at h=1
h=float(load_profile['h'].iloc[0] if 'h' in load_profile.columns else load_profile.iloc[0,0])
print('h=',h, 'T=',task['hours'])
load_by_bus=np.zeros(n_bus)
for _,row in net.load.iterrows():
    if row.in_service:
        load_by_bus[bus_idx[int(row.bus)]] += row.p_mw * h
print('total load', load_by_bus.sum())
print('load_by_bus', load_by_bus)

# branch limit order: lines then trafos as limits.csv
limit=np.array(limits['normal_mw'].values, dtype=float)
n_br=len(limit)
print('n_br', n_br)

# compute PTDF columns
slack_bus=int(net.ext_grid.iloc[0]['bus'])
print('slack bus', slack_bus)

def run_dc_flow_with_inj(netbase, inj_bus, slack_bus):
    n=copy.deepcopy(netbase)
    # zero all injections/loads
    n.load['p_mw']=0.0
    n.load['q_mvar']=0.0
    n.sgen['p_mw']=0.0
    n.sgen['q_mvar']=0.0
    n.gen['p_mw']=0.0
    # keep ext_grid slack; set vm? default
    # add 1 MW gen at inj_bus and 1 MW load at slack_bus
    pp.create_sgen(n, bus=inj_bus, p_mw=1.0, q_mvar=0.0, name='ptdf_sgen')
    pp.create_load(n, bus=slack_bus, p_mw=1.0, q_mvar=0.0, name='ptdf_load')
    pp.rundcpp(n, init='flat')
    # collect flows: lines p_from_mw, trafos p_hv_mw
    f=[]
    if 'p_from_mw' in n.res_line.columns:
        f.extend(n.res_line['p_from_mw'].values)
    else:
        f.extend(n.res_line['p_from_mw'].values)
    if 'p_hv_mw' in n.res_trafo.columns:
        f.extend(n.res_trafo['p_hv_mw'].values)
    elif 'p_from_mw' in n.res_trafo.columns:
        f.extend(n.res_trafo['p_from_mw'].values)
    else:
        raise KeyError('no trafo flow')
    return np.array(f, dtype=float)

PTDF=np.zeros((n_br,n_bus))
for b in buses:
    if b==slack_bus:
        PTDF[:,bus_idx[b]]=0.0
    else:
        f=run_dc_flow_with_inj(net, b, slack_bus)
        PTDF[:,bus_idx[b]]=f
        if b==8:
            print('col bus8 sample', f[:5], f[33:])
print('PTDF computed, shape', PTDF.shape)
print('max abs PTDF', np.abs(PTDF).max())
# sanity: row sums should be ~0
print('row sum max', np.abs(PTDF.sum(axis=1)).max())

# units
unit_ids=gens['gen_id'].tolist()
unit_bus=gens['bus'].values.astype(int)
unit_pmax=gens['p_max_mw'].values.astype(float)
n_units=len(unit_ids)
print('n_units', n_units)
print(unit_ids)
print(unit_bus)
print(unit_pmax)

# variables: [p_units (n_units), L]
nvar=n_units+1
c=np.zeros(nvar); c[-1]=-1.0

# equality: power balance sum p - L = total_load
A_eq=np.zeros((1,nvar))
A_eq[0,:n_units]=1.0
A_eq[0,-1]=-1.0
b_eq=np.array([load_by_bus.sum()])

# bounds
bounds=[(0.0, pmax) for pmax in unit_pmax] + [(0.0, None)]

# inequality: branch flow constraints: -limit <= PTDF @ P_bus <= limit
# P_bus = B @ p_units - load_by_bus - L*e8, where B is bus-unit incidence; e8 unit vector for bus8
B=np.zeros((n_bus,n_units))
for j,(bus,pmax) in enumerate(zip(unit_bus,unit_pmax)):
    B[bus_idx[int(bus)], j] = 1.0

# flow = PTDF @ P_bus
# = (PTDF @ B) p - PTDF @ load - L * PTDF[:,bus8]
M = PTDF @ B  # n_br x n_units
ptdf_load = PTDF @ load_by_bus  # n_br
ptdf_dc = PTDF[:, bus_idx[8]]    # n_br

# upper: M p - L*ptdf_dc <= limit + ptdf_load? Wait flow = M p - ptdf_load - L*ptdf_dc
# flow <= limit => M p - L*ptdf_dc <= limit + ptdf_load
# flow >= -limit => -M p + L*ptdf_dc <= limit - ptdf_load? Let's do carefully.
# f = M p - ptdf_load - L*ptdf_dc
# f <= limit: M p - L*ptdf_dc <= limit + ptdf_load
# -f <= limit: -M p + L*ptdf_dc <= limit - ptdf_load
A_ub=np.zeros((2*n_br,nvar))
b_ub=np.zeros(2*n_br)
A_ub[:n_br,:n_units]=M
A_ub[:n_br,-1]=-ptdf_dc
b_ub[:n_br]=limit + ptdf_load
A_ub[n_br:,:n_units]=-M
A_ub[n_br:,-1]=ptdf_dc
b_ub[n_br:]=limit - ptdf_load

print('Solve LP...')
res=opt.linprog(c=c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')
print('status', res.status, res.message)
print('success', res.success)
print('objective', -res.fun)
print('L', res.x[-1])
print('p units')
for i,uid in enumerate(unit_ids):
    print(uid, res.x[i])
print('sum p', res.x[:n_units].sum(), 'load+dc', load_by_bus.sum()+res.x[-1])
# Check constraints
p=res.x[:n_units]; L=res.x[-1]
P_bus=B@p - load_by_bus
P_bus[bus_idx[8]] -= L
f=PTDF@P_bus
print('flow min/max vs limit:')
print('min margin', (limit - np.abs(f)).min())
for k in range(n_br):
    if abs(f[k]) > limit[k] + 1e-7:
        print('viol', limits['branch_id'].iloc[k], f[k], limit[k])
# Save results and matrices for later
np.save('PTDF.npy', PTDF)
np.save('M.npy', M)
np.save('load_by_bus.npy', load_by_bus)
np.save('ptdf_load.npy', ptdf_load)
np.save('ptdf_dc.npy', ptdf_dc)
with open('lp_solution.json','w') as fp:
    json.dump({'L':float(L), 'dispatch':{uid:float(res.x[i]) for i,uid in enumerate(unit_ids)}, 'status':int(res.status)}, fp, indent=2)
print('saved')
