import numpy as np, pandas as pd, pandapower as pp, time

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
B = float(net.load.p_mw.sum())
total_cap = float(gens.p_max_mw.sum())
loads_base = net.load.p_mw.values.copy()
loads_q_base = net.load.q_mvar.values.copy()

gen_idx = gens[gens.gen_id.str.startswith('gen_')].gen_id.str.split('_').str[1].astype(int).values
sgen_idx = gens[gens.gen_id.str.startswith('sgen_')].gen_id.str.split('_').str[1].astype(int).values
ext_idx = gens[gens.gen_id.str.startswith('ext_grid_')].gen_id.str.split('_').str[2].astype(int).values
gen_cap = gens.loc[gens.gen_id.str.startswith('gen_'),'p_max_mw'].values.astype(float)
sgen_cap = gens.loc[gens.gen_id.str.startswith('sgen_'),'p_max_mw'].values.astype(float)
ext_cap = gens.loc[gens.gen_id.str.startswith('ext_grid_'),'p_max_mw'].values.astype(float)

sol=np.load('lp_solution.npz'); P=float(sol['P'][0]); x=sol['x']; d=sol['d']; r=sol['r']
bounds=np.load('bounds.npz'); h=bounds['h']
T=len(h)

pp.create_load(net, bus=6, p_mw=0.0, q_mvar=0.0, name='dc')
dc_idx = net.load.index[net.load.name=='dc'][0]

limits=pd.read_csv('limits.csv')
line_idx=[]; trafo_idx=[]
for _,row in limits.iterrows():
    typ,idx=row.branch_id.rsplit('_',1); idx=int(idx)
    if typ=='line': line_idx.append(idx)
    else: trafo_idx.append(idx)
line_idx=np.array(line_idx); trafo_idx=np.array(trafo_idx)
L_line=limits.loc[limits.branch_id.str.startswith('line_'),'normal_mw'].values.astype(float)
L_trafo=limits.loc[limits.branch_id.str.startswith('trafo_'),'normal_mw'].values.astype(float)

def run_hour_inplace(t):
    ht=h[t]; xt=x[t]
    net.load.iloc[:len(loads_base), net.load.columns.get_loc('p_mw')] = loads_base*ht
    net.load.iloc[:len(loads_base), net.load.columns.get_loc('q_mvar')] = loads_q_base*ht
    net.load.at[dc_idx,'p_mw'] = xt
    net.load.at[dc_idx,'q_mvar'] = 0.0
    S = ht*B + xt
    net.gen.loc[gen_idx, 'p_mw'] = gen_cap * S / total_cap
    net.sgen.loc[sgen_idx, 'p_mw'] = sgen_cap * S / total_cap
    net.ext_grid.loc[ext_idx, 'p_mw'] = ext_cap * S / total_cap
    pp.rundcpp(net, trafo_model='t', check_connectivity=False)
    lf = net.res_line.p_from_mw.values[line_idx]
    tf = net.res_trafo.p_hv_mw.values[trafo_idx]
    return lf, tf

t0=time.time()
max_line_viol=0.0; max_trafo_viol=0.0
worst_line=None; worst_trafo=None
for t in range(T):
    lf,tf=run_hour_inplace(t)
    line_abs=np.abs(lf)
    trafo_abs=np.abs(tf)
    line_viol=float(np.max(line_abs/L_line - 1.0))
    trafo_viol=float(np.max(trafo_abs/L_trafo - 1.0))
    if line_viol>max_line_viol:
        max_line_viol=line_viol
        j=int(np.argmax(line_abs/L_line))
        worst_line=(t+1, limits.branch_id[line_idx[j]], line_abs[j], L_line[j])
    if trafo_viol>max_trafo_viol:
        max_trafo_viol=trafo_viol
        j=int(np.argmax(trafo_abs/L_trafo))
        worst_trafo=(t+1, limits.branch_id[33+trafo_idx[j]], trafo_abs[j], L_trafo[j])
    if (t+1)%1000==0:
        print('processed', t+1, 'elapsed', time.time()-t0, 'max_line_viol', max_line_viol, 'max_trafo_viol', max_trafo_viol)
print('DONE', time.time()-t0)
print('max_line_viol', max_line_viol, 'worst', worst_line)
print('max_trafo_viol', max_trafo_viol, 'worst', worst_trafo)
print('All line ok?', max_line_viol <= 1e-8)
print('All trafo ok?', max_trafo_viol <= 1e-8)
