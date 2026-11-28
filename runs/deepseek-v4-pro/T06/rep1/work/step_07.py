import pandapower as pp, pandas as pd, numpy as np, warnings, json
warnings.filterwarnings('ignore')

net0 = pp.from_json('network.json')
P_bg = net0.load['p_mw'].sum()
gen_df = pd.read_csv('generators.csv')
P_sum = gen_df['p_max_mw'].sum()
print('P_bg', P_bg, 'P_sum', P_sum)

def build(Pdc):
    net = pp.from_json('network.json')
    factor = (P_bg + Pdc) / P_sum
    net.gen['p_mw'] = net.gen['max_p_mw'] * factor
    net.sgen['p_mw'] = net.sgen['max_p_mw'] * factor
    pp.create_sgen(net, 12, p_mw=197.0*factor, max_p_mw=197.0, name='ext_grid_0_as_sgen')
    pp.create_load(net, 13, p_mw=Pdc, name='data_center')
    return net

limits = pd.read_csv('limits.csv')
limits.loc[limits.branch_id=='line_17', 'normal_mw'] = 460.121
limits.loc[limits.branch_id=='line_17', 'emergency_mw'] = 552.145

def get_flows(net):
    flows = {}
    for _,row in limits.iterrows():
        bid=row.branch_id
        if bid.startswith('line_'):
            i=int(bid.split('_')[1]); f=net.res_line.at[i,'p_from_mw']
        else:
            i=int(bid.split('_')[1]); f=net.res_trafo.at[i,'p_hv_mw']
        flows[bid]=f
    return flows

def run_scenario(Pdc, outage=None):
    net=build(Pdc)
    if outage is not None:
        bid=outage
        if bid.startswith('line_'):
            i=int(bid.split('_')[1]); net.line.at[i,'in_service']=False
        else:
            i=int(bid.split('_')[1]); net.trafo.at[i,'in_service']=False
    pp.rundcpp(net, calculate_voltage_angles=True)
    if net.res_bus.va_degree.isna().any():
        return None, False
    return get_flows(net), True

# compute a and b for all scenarios
delta = 100.0
records=[]
# base
f0, ok = run_scenario(0.0)
f1, ok1 = run_scenario(delta)
if not (ok and ok1): raise RuntimeError('base failed')
for bid, a in f0.items():
    b = (f1[bid] - a)/delta
    records.append({'scenario':'base','outage':None,'branch':bid,'a':a,'b':b})

# outages
skipped=[]
for out in limits['branch_id']:
    f0, ok = run_scenario(0.0, out)
    f1, ok1 = run_scenario(delta, out)
    if not (ok and ok1):
        skipped.append(out)
        continue
    for bid, a in f0.items():
        if bid==out: continue
        b = (f1[bid] - a)/delta
        records.append({'scenario':'out','outage':out,'branch':bid,'a':a,'b':b})

df = pd.DataFrame(records)
print('skipped outages', skipped)
print('records', len(df))

# Solve max P subject to |a+bP| <= limit for each record
upper = np.inf
lower = 0.0
violations_at_zero=[]
for _, r in df.iterrows():
    a=r['a']; b=r['b']
    if r['scenario']=='base':
        limit = limits.loc[limits.branch_id==r['branch'],'normal_mw'].iloc[0]
    else:
        limit = limits.loc[limits.branch_id==r['branch'],'emergency_mw'].iloc[0]
    # upper bound from |a+bP|<=limit
    # a+bP <= L -> bP <= L-a
    if b > 1e-12:
        ub = (limit - a)/b
        if ub < upper: upper = ub
    elif b < -1e-12:
        # a+bP >= -L -> bP >= -L-a, divide negative flips
        ub = (-limit - a)/b
        if ub < upper: upper = ub
    else:
        if abs(a) > limit + 1e-9:
            print('infeasible b=0', r['branch'], r['scenario'], r['outage'], a, limit)
    # lower bound P>=0: from opposite inequalities maybe
    # ignore lower unless >0
print('upper Pmax', upper)
# also compute lower constraints (P >= something) to check >0 not issue
max_lower=0.0
for _, r in df.iterrows():
    a=r['a']; b=r['b']
    if r['scenario']=='base':
        limit = limits.loc[limits.branch_id==r['branch'],'normal_mw'].iloc[0]
    else:
        limit = limits.loc[limits.branch_id==r['branch'],'emergency_mw'].iloc[0]
    if b > 1e-12:
        lb = (-limit - a)/b
    elif b < -1e-12:
        lb = (limit - a)/b
    else:
        lb = -np.inf
    if lb > max_lower:
        max_lower = lb
print('max lower', max_lower)
Pmax = upper if np.isfinite(upper) else None
print('Pmax candidate', Pmax)

# find active constraints near Pmax
active=[]
for _, r in df.iterrows():
    a=r['a']; b=r['b']
    if r['scenario']=='base':
        limit = limits.loc[limits.branch_id==r['branch'],'normal_mw'].iloc[0]
    else:
        limit = limits.loc[limits.branch_id==r['branch'],'emergency_mw'].iloc[0]
    val = abs(a+b*Pmax)
    if limit - val < 1e-6:
        active.append((r['scenario'], r['outage'], r['branch'], a, b, limit, val))
print('active count', len(active))
for x in active[:20]: print(x)
