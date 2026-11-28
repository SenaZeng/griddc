import pandapower as pp
import pandas as pd
import numpy as np
import json

# Load data
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')
S = gens.p_max_mw.sum()
B = net.load.p_mw.sum()
print('S,B',S,B)

def setup_net():
    n = pp.from_json('network.json')
    # set all gen/sgen p_mw to zero initially, controllable false maybe not needed
    return n

def set_scenario(n, X, h, dc_power):
    """
    Set generation proportional to all units incl ext_grid (added as sgen at bus12).
    Set background loads = h * base load at each bus (we store base in n.load? use original?).
    Add DC load at bus22 = dc_power.
    Total load = h*B + dc_power. X should equal that.
    """
    # remove previously added dc load and ext_gen sgen if any
    # We'll create fresh each time instead. But here we assume fresh from setup with base loads.
    # Loads: set p_mw = h * base_load. Need base load values from original net. We can store.
    pass

# We'll create fresh networks for each scenario to avoid contamination.
base_loads = net.load[['bus','p_mw']].copy()
# store bus map from load indices to original p_mw
load_p = net.load.p_mw.copy()

def run_scenario(X, dc_power, h=1.0):
    """X = total load = h*B + dc_power; h scales background."""
    n = pp.from_json('network.json')
    # set loads background
    for idx in n.load.index:
        n.load.at[idx, 'p_mw'] = load_p[idx] * h
    # add DC load at bus 22
    if dc_power != 0:
        pp.create_load(n, 22, p_mw=dc_power, q_mvar=0, name='dc')
    # set gen p_mw according to rule A, including ext_grid share as sgen
    for idx in n.gen.index:
        p = gens.loc[gens.gen_id==f'gen_{idx}', 'p_max_mw'].iloc[0]
        n.gen.at[idx, 'p_mw'] = p/S * X
    for idx in n.sgen.index:
        p = gens.loc[gens.gen_id==f'sgen_{idx}', 'p_max_mw'].iloc[0]
        n.sgen.at[idx, 'p_mw'] = p/S * X
    # ext_grid_0 share
    pp.create_sgen(n, 12, p_mw=197.0/S*X, q_mvar=0, name='ext_grid_share')
    pp.rundcpp(n, trafo_model='pi', init='flat')
    return n

# base background h=1 no DC
n0 = run_scenario(B, 0.0, 1.0)
F0_line = n0.res_line.p_from_mw.values.copy()
F0_trafo = n0.res_trafo.p_hv_mw.values.copy()
# scenario with +1 MW DC at h=1
n1 = run_scenario(B+1.0, 1.0, 1.0)
F1_line = n1.res_line.p_from_mw.values.copy()
F1_trafo = n1.res_trafo.p_hv_mw.values.copy()
s_line = F1_line - F0_line
s_trafo = F1_trafo - F0_trafo
print('F0_line', F0_line)
print('s_line', s_line)
print('F0_trafo', F0_trafo)
print('s_trafo', s_trafo)
print('ext_grid res base', n0.res_ext_grid.p_mw.values, 'sens', n1.res_ext_grid.p_mw.values)
# Save arrays
np.savez('coeffs.npz', F0_line=F0_line, F0_trafo=F0_trafo, s_line=s_line, s_trafo=s_trafo, B=B, S=S)
