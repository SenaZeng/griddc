import pandapower as pp, pandas as pd, numpy as np

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
D_base = net.load.p_mw.sum()
Pmax_total = gens.p_max_mw.sum()

def run_case(h, Pdc):
    n = pp.from_json('network.json')
    n.gen = n.gen.drop(n.gen.index)
    n.sgen = n.sgen.drop(n.sgen.index)
    n.ext_grid['p_mw'] = 0.0
    n.load['p_mw'] = n.load['p_mw'] * h
    n.load['q_mvar'] = n.load['q_mvar'] * h
    if Pdc != 0:
        pp.create_load(n, bus=6, p_mw=Pdc, q_mvar=0, name='dc')
    total_load = D_base * h + Pdc
    for _, g in gens.iterrows():
        p = g.p_max_mw / Pmax_total * total_load
        pp.create_sgen(n, bus=int(g.bus), p_mw=p, q_mvar=0, name=str(g.gen_id))
    pp.rundcpp(n)
    return n

n_base = run_case(1.0, 0.0)
n_delta = run_case(0.0, 1.0)
base_line = n_base.res_line.p_from_mw.values.copy()
delta_line = n_delta.res_line.p_from_mw.values.copy()
base_trafo = n_base.res_trafo.p_hv_mw.values.copy()
delta_trafo = n_delta.res_trafo.p_hv_mw.values.copy()

h = 0.6231; P = 123.45
n_test = run_case(h, P)
line_test = n_test.res_line.p_from_mw.values
trafo_test = n_test.res_trafo.p_hv_mw.values
pred_line = h*base_line + P*delta_line
pred_trafo = h*base_trafo + P*delta_trafo
print('max line diff', np.max(np.abs(line_test - pred_line)))
print('max trafo diff', np.max(np.abs(trafo_test - pred_trafo)))
print('line actual first', line_test[:3])
print('line pred first', pred_line[:3])
print('trafo actual', trafo_test)
print('trafo pred', pred_trafo)
