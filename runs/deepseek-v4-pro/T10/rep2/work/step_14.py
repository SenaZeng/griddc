import pandapower as pp
import pandas as pd
import numpy as np
import copy

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
B = net.load.p_mw.sum()
total_cap = gens.p_max_mw.sum()

def set_dispatch(net, S):
    for idx, row in gens.iterrows():
        p = row.p_max_mw * S / total_cap
        gid = row.gen_id
        if gid.startswith('gen_'):
            i = int(gid.split('_')[1]); net.gen.at[i,'p_mw']=p
        elif gid.startswith('sgen_'):
            i = int(gid.split('_')[1]); net.sgen.at[i,'p_mw']=p
        elif gid.startswith('ext_grid_'):
            i = int(gid.split('_')[2]); net.ext_grid.at[i,'p_mw']=p

def run_base(S, add_dc=False, model='t'):
    n=copy.deepcopy(net)
    set_dispatch(n, S)
    if add_dc:
        n.load.p_mw=0.0; n.load.q_mvar=0.0
        pp.create_load(n, bus=6, p_mw=1.0, q_mvar=0.0)
    pp.rundcpp(n, trafo_model=model, check_connectivity=False)
    if not n.converged: raise RuntimeError('nonconverged')
    return n

for model in ['t','pi']:
    n_bg=run_base(B, add_dc=False, model=model)
    n_dc=run_base(1.0, add_dc=True, model=model)
    Fb_l=n_bg.res_line.p_from_mw.values.copy(); Fd_l=n_dc.res_line.p_from_mw.values.copy()
    Fb_t=n_bg.res_trafo.p_hv_mw.values.copy(); Fd_t=n_dc.res_trafo.p_hv_mw.values.copy()
    print('model', model)
    print('trafo Fb', Fb_t)
    print('trafo Fd', Fd_t)
    print('line max diff between models? comparing later')
    if model=='t':
        np.savez('coeffs_t.npz', F_bg_line=Fb_l, F_dc_line=Fd_l, F_bg_trafo=Fb_t, F_dc_trafo=Fd_t, B=np.array([B]), total_cap=np.array([total_cap]))
    else:
        np.savez('coeffs_pi.npz', F_bg_line=Fb_l, F_dc_line=Fd_l, F_bg_trafo=Fb_t, F_dc_trafo=Fd_t)
