import pandapower as pp
import pandas as pd
import numpy as np
import copy, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
loads_orig = net.load.p_mw.copy()
B = loads_orig.sum()
total_cap = gens.p_max_mw.sum()

def set_dispatch(net, S):
    for idx, row in gens.iterrows():
        p = row.p_max_mw * S / total_cap
        gid = row.gen_id
        if gid.startswith('gen_'):
            i = int(gid.split('_')[1]); net.gen.at[i, 'p_mw'] = p
        elif gid.startswith('sgen_'):
            i = int(gid.split('_')[1]); net.sgen.at[i, 'p_mw'] = p
        elif gid.startswith('ext_grid_'):
            i = int(gid.split('_')[2]); net.ext_grid.at[i, 'p_mw'] = p
        else: raise ValueError(gid)

def run_base(S, add_dc=False):
    n = copy.deepcopy(net)
    set_dispatch(n, S)
    if add_dc:
        n.load.p_mw = 0.0; n.load.q_mvar = 0.0
        pp.create_load(n, bus=6, p_mw=1.0, q_mvar=0.0)
    pp.rundcpp(n, trafo_model='pi', check_connectivity=False)
    if not n.converged: raise RuntimeError('nonconverged')
    return n

n_bg = run_base(B, add_dc=False)
n_dc = run_base(1.0, add_dc=True)
F_bg_line = n_bg.res_line.p_from_mw.values.copy()
F_dc_line = n_dc.res_line.p_from_mw.values.copy()
F_bg_trafo = n_bg.res_trafo.p_hv_mw.values.copy()
F_dc_trafo = n_dc.res_trafo.p_hv_mw.values.copy()
print('line F_bg', F_bg_line)
print('line F_dc', F_dc_line)
print('trafo F_bg', F_bg_trafo)
print('trafo F_dc', F_dc_trafo)

# Build arrays in limits order
F_bg=[]; F_dc=[]; L=[]
for _, row in limits.iterrows():
    bid=row.branch_id
    typ, idx = bid.rsplit('_',1)
    idx=int(idx)
    if typ=='line':
        F_bg.append(F_bg_line[idx]); F_dc.append(F_dc_line[idx])
    elif typ=='trafo':
        F_bg.append(F_bg_trafo[idx]); F_dc.append(F_dc_trafo[idx])
    L.append(row.normal_mw)
F_bg=np.array(F_bg); F_dc=np.array(F_dc); L=np.array(L)
print('n_branches', len(L))
# Save base arrays
np.savez('coeffs.npz', F_bg=F_bg, F_dc=F_dc, L=L, B=np.array([B]), total_cap=np.array([total_cap]))

# rigid max: for each constraint, derive P bound
# F_dc*P <= L - h*F_bg and -F_dc*P <= L + h*F_bg
lp = pd.read_csv('load_profile.csv')
h = lp.h.values.astype(float)
Pmin = 0.0; Pmax = 1e6
active_constraints=[]
for i in range(len(L)):
    Fb = F_bg[i]; Fd = F_dc[i]; lim = L[i]
    # inequalities: Fd*P <= lim - h*Fb ; -Fd*P <= lim + h*Fb
    # For P>=0, get upper bounds
    if Fd > 0:
        ub = (lim - h*Fb)/Fd
        lb = -(lim + h*Fb)/Fd  # but P >= max? lower bound for P, likely negative
        # min ub over hours
        m = ub.min()
        if m < Pmax:
            Pmax=m; active_constraints.append((i,'Fd>0 ub'))
    elif Fd < 0:
        # Fd*P <= lim - h*Fb => P >= (lim - h*Fb)/Fd (since divide neg)
        # -Fd*P <= lim + h*Fb => P <= -(lim + h*Fb)/Fd? wait -Fd>0, P <= (lim+h*Fb)/(-Fd)
        lb = (lim - h*Fb)/Fd  # lower bound
        ub = -(lim + h*Fb)/Fd  # actually (lim+hFb)/(-Fd)
        m = ub.min()
        if m < Pmax: Pmax=m; active_constraints.append((i,'Fd<0 ub'))
    else:
        # Fd=0: need |h*Fb|<=lim all hours
        if (np.abs(h*Fb)>lim).any():
            print('infeasible branch', i)
print('rigid Pmax', Pmax)
print('active constraints', active_constraints[-10:])
# compute limiting hour details
for i,typ in active_constraints[-5:]:
    Fb=F_bg[i]; Fd=F_dc[i]; lim=L[i]
    if Fd>0:
        vals=(lim-h*Fb)/Fd
        j=np.argmin(vals)
        print('branch',limits.branch_id[i],'hour',j+1,'h',h[j],'Pmax',vals[j])
    elif Fd<0:
        vals=-(lim+h*Fb)/Fd
        j=np.argmin(vals)
        print('branch',limits.branch_id[i],'hour',j+1,'h',h[j],'Pmax',vals[j])
