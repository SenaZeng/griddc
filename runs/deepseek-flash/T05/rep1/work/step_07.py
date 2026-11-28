import pandapower as pp, numpy as np, json, pandas as pd
net = pp.from_json('network.json')
print(net.trafo[['hv_bus','lv_bus','sn_mva','vk_percent','shift_degree','tap_side','tap_neutral','tap_pos','tap_step_percent','parallel']])

nb = len(net.bus)
print('nb', nb, 'L_bg', net.load.p_mw.sum())

def make_base():
    n = pp.from_json('network.json')
    n.load.drop(n.load.index, inplace=True)
    n.gen.drop(n.gen.index, inplace=True)
    n.sgen.drop(n.sgen.index, inplace=True)
    n.shunt.drop(n.shunt.index, inplace=True)
    return n

slack = 12
n = make_base()
# zero injection run
pp.rundcpp(n)
def flows(n):
    f = np.concatenate([n.res_line.p_from_mw.values, n.res_trafo.p_hv_mw.values])
    return f
fshift = flows(n)
print('shift flows max', np.abs(fshift).max())
print(fshift)
