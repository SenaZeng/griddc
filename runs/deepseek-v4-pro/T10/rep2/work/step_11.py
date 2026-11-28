import numpy as np, pandas as pd, pandapower as pp, copy, json, time

dcoeff = np.load('coeffs.npz')
F_bg_all = dcoeff['F_bg']; F_dc_all = dcoeff['F_dc']; L_all=dcoeff['L']
sol = np.load('lp_solution.npz')
P=float(sol['P'][0]); d=sol['d']; r=sol['r']; x=sol['x']
bounds=np.load('bounds.npz'); h=bounds['h']

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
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

def run_hour(t):
    ht=h[t]; xt=x[t]
    n=copy.deepcopy(net)
    # set loads
    n.load.p_mw = n.load.p_mw * ht
    n.load.q_mvar = n.load.q_mvar * ht
    pp.create_load(n, bus=6, p_mw=xt, q_mvar=0.0)
    S = ht*B + xt
    set_dispatch(n, S)
    pp.rundcpp(n, trafo_model='pi', check_connectivity=False)
    # collect flows
    line_f = n.res_line.p_from_mw.values.astype(float)
    trafo_f = n.res_trafo.p_hv_mw.values.astype(float)
    return line_f, trafo_f

# map full coeff arrays to lines/trafos separately for comparison
# line F_bg/F_dc for line indices 0..32, trafo 0..4
line_Fb = F_bg_all[:33]; line_Fd = F_dc_all[:33]
trafo_Fb = F_bg_all[33:]; trafo_Fd = F_dc_all[33:]

for t in [0, 100, 6364, 6365, 8441, 8735]:
    lf, tf = run_hour(t)
    pred_l = h[t]*line_Fb + x[t]*line_Fd
    pred_t = h[t]*trafo_Fb + x[t]*trafo_Fd
    print('t', t+1, 'h', h[t], 'x', x[t], 'max line diff', np.max(np.abs(lf-pred_l)), 'max trafo diff', np.max(np.abs(tf-pred_t)))
    print('line flows OK?', np.max(np.abs(lf)), 'limit max', L_all[:33].max())
