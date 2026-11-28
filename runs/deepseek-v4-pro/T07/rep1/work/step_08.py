import pandapower as pp, pandas as pd, numpy as np, warnings, json
warnings.filterwarnings('ignore')

net = pp.from_json('network.json')
orig_load = net.load.p_mw.copy()
Pmax_total = 3405.0
P0 = orig_load.sum()
limits = pd.read_csv('limits.csv')
load_profile = pd.read_csv('load_profile.csv')

# Add ext_grid share sgen once
if not ((net.sgen.bus==12) & (net.sgen.name=='ext_grid_share')).any():
    pp.create_sgen(net, 12, p_mw=0, name='ext_grid_share', max_p_mw=197, min_p_mw=0, controllable=False)
else:
    pass

def run_case(h, D):
    net.load.p_mw = orig_load * h
    # data center at bus 6
    mask = net.load.bus==6
    net.load.loc[mask, 'p_mw'] += D
    total_load = P0*h + D
    alpha = total_load / Pmax_total
    net.gen.p_mw = net.gen.max_p_mw.values * alpha
    net.sgen.p_mw = net.sgen.max_p_mw.values * alpha
    # ext_grid_share p_mw
    net.sgen.loc[(net.sgen.bus==12)&(net.sgen.name=='ext_grid_share'), 'p_mw'] = 197.0 * alpha
    pp.rundcpp(net, check_connectivity=False)
    line_flows = net.res_line.p_from_mw.values.copy()
    trafo_flows = net.res_trafo.p_hv_mw.values.copy()
    flows = np.concatenate([line_flows, trafo_flows])
    return flows

# sensitivity at h=0,D=1
sens = run_case(0.0, 1.0)
print('sensitivity first/last', sens[:5], sens[-5:])
print('sensitivity max abs', np.max(np.abs(sens)))

# Check base D=0 for each hour and compute max D
branch_ids = limits.branch_id.values
norm_limits = limits.normal_mw.values
rows=[]
for idx,row in load_profile.iterrows():
    h = row.h
    t = row.hour
    base = run_case(h, 0.0)
    # compute D max from branch constraints
    D_candidates=[]
    for i in range(len(norm_limits)):
        s=sens[i]; b=base[i]; L=norm_limits[i]
        if s > 1e-12:
            D_candidates.append((L - b)/s)
        elif s < -1e-12:
            D_candidates.append((-L - b)/s)  # because b + D*s >= -L => D <= (-L-b)/s (s negative)
        else:
            pass
    D_branch = min(D_candidates) if D_candidates else np.inf
    D_gen = Pmax_total - h*P0
    D_max = min(D_branch, D_gen)
    if D_max < -1e-9:
        print('NEGATIVE', t, h, D_branch, D_gen)
    rows.append((t,h,base[0],D_branch,D_gen,D_max))
res=pd.DataFrame(rows, columns=['hour','h','base_line0','D_branch','D_gen','D_max'])
print(res.head())
print('min D_branch', res.D_branch.min(), 'at hour', res.loc[res.D_branch.idxmin()])
print('min D_max', res.D_max.min(), 'at hour', res.loc[res.D_max.idxmin()])
print('overall max D', res.D_max.min())
# print active binding constraints for min hour
t=res.loc[res.D_max.idxmin(),'hour']; h=res.loc[res.D_max.idxmin(),'h']
print('binding hour', t, h)
base=run_case(h,0)
for i in range(len(norm_limits)):
    s=sens[i]; b=base[i]; L=norm_limits[i]
    if abs(b + res.D_max.min()*s - L) < 1e-6 or abs(b + res.D_max.min()*s + L) < 1e-6:
        print('bind', branch_ids[i], 'base', b, 'sens', s, 'limit', L, 'flow', b+res.D_max.min()*s)
# Also check all constraints at optimum? Later.
