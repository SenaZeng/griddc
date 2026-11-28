import pandapower as pp
import pandas as pd
import numpy as np
import copy
import json

# Read input data
net_base = pp.from_json('network.json')
gen_df = pd.read_csv('generators.csv')
lim_df = pd.read_csv('limits.csv')
profile = pd.read_csv('load_profile.csv')
h = profile['h'].to_numpy(dtype=float)

# Per-bus background load at h=1 and generator capacity (from generators.csv)
load_per_bus = net_base.load[['bus', 'p_mw']].groupby('bus').sum()
gen_per_bus = gen_df.groupby('bus')['p_max_mw'].sum()
n_bus = len(net_base.bus)

L0 = np.zeros(n_bus)
L0[load_per_bus.index.to_numpy()] = load_per_bus['p_mw'].to_numpy()
C = np.zeros(n_bus)
C[gen_per_bus.index.to_numpy()] = gen_per_bus.to_numpy()

S_L = L0.sum()
S_G = C.sum()

# Net injection vectors for the two independent terms:
# flow(t, P) = h(t) * flow(I_a) + P * flow(I_b)
I_a = C * (S_L / S_G) - L0                      # h-term
I_b = C / S_G - (np.arange(n_bus) == 6).astype(float)  # P-term (bus 6 is data center)

def injection_flows(inj):
    """Run pandapower DC power flow for a balanced bus-injection vector."""
    net = copy.deepcopy(net_base)
    net.load['in_service'] = False
    net.gen['in_service'] = False
    net.sgen['in_service'] = False

    for b in np.where(np.abs(inj) > 1e-9)[0]:
        val = inj[b]
        if val > 0:
            pp.create_sgen(net, b, p_mw=float(val), q_mvar=0.0, in_service=True)
        else:
            pp.create_load(net, b, p_mw=float(-val), q_mvar=0.0, in_service=True)

    pp.rundcpp(net, check_connectivity=False)
    line = net.res_line['p_from_mw'].to_numpy(dtype=float).copy()
    trafo = net.res_trafo['p_hv_mw'].to_numpy(dtype=float).copy()
    return line, trafo

line_a, trafo_a = injection_flows(I_a)
line_b, trafo_b = injection_flows(I_b)

F_a = np.concatenate([line_a, trafo_a])
F_b = np.concatenate([line_b, trafo_b])
limits = lim_df['normal_mw'].to_numpy(dtype=float)

# Feasible interval for P. Also include generation capacity rule:
# h*S_L + P <= S_G for every hour.
upper = S_G - h.max() * S_L
lower = 0.0

for a, b, lim in zip(F_a, F_b, limits):
    for ht in h:
        if abs(b) < 1e-12:
            # Then the flow must already be within the limit for all h.
            assert abs(a * ht) <= lim + 1e-7
            continue
        lo = (-lim - a * ht) / b
        hi = (lim - a * ht) / b
        if lo > hi:
            lo, hi = hi, lo
        lower = max(lower, lo)
        upper = min(upper, hi)

P_max = float(upper)
assert lower <= upper + 1e-8

with open('answer.json', 'w', encoding='utf-8') as f:
    json.dump({'value': P_max}, f)

print('P_max =', repr(P_max))
print('written answer.json')
