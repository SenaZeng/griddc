import pandapower as pp
import pandas as pd, numpy as np, json, networkx as nx, os, time

# Load data
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')
P = 157.3
Ptot = gens.p_max_mw.sum()
print('Ptot', Ptot)
# Set gen/sgen min=0, max from gens? We'll set max/min according to original net? Use generators.csv mapping?
# For simplicity set max_p_mw to original (matches gens), min 0. Set ext_grid limits huge.
net.gen['min_p_mw'] = 0.0
net.sgen['min_p_mw'] = 0.0
net.ext_grid['min_p_mw'] = -1e9
net.ext_grid['max_p_mw'] = 1e9

# Load base sum
load_buses = net.load[net.load.in_service].bus.values
load_base = net.load[net.load.in_service].p_mw.values.copy()
Bg = load_base.sum()
print('Bg', Bg)

# Create generator pmax arrays for gen and sgen
gen_pmax = net.gen.max_p_mw.values.astype(float)
sgen_pmax = net.sgen.max_p_mw.values.astype(float)
nonslack_sum = gen_pmax.sum() + sgen_pmax.sum()
print('nonslack_sum', nonslack_sum, 'slack max', Ptot-nonslack_sum)

def set_case(h, x):
    total_load = h*Bg + x
    s = total_load / Ptot
    net.gen.p_mw = gen_pmax * s
    net.sgen.p_mw = sgen_pmax * s
    # set loads: background = h*base at each bus; dc load at bus7 = x
    for idx in net.load.index:
        if net.load.at[idx,'in_service']:
            bus = int(net.load.at[idx,'bus'])
            base = net.load.at[idx,'p_mw']
            val = h*base
            if bus == 7:
                val += x
            net.load.at[idx,'p_mw'] = val
        else:
            net.load.at[idx,'p_mw'] = 0.0

def run_flows(h, x):
    set_case(h,x)
    pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True)
    # extract line flows by index
    line_flows = net.res_line.p_from_mw.values.copy()
    trafo_flows = net.res_trafo.p_from_hv_mw.values.copy()
    return line_flows, trafo_flows

# Test normal
line_f_bg, trafo_f_bg = run_flows(1.0, 0.0)
line_f_dc, trafo_f_dc = run_flows(0.0, 1.0)
print('normal line bg first 5', line_f_bg[:5])
print('normal line dc first 5', line_f_dc[:5])
print('slack res', net.res_ext_grid.p_mw.values, 'expected', 197/Ptot*Bg)
print('slack dc', net.res_ext_grid.p_mw.values, 'expected', 197/Ptot*1)
