import json, os
code = '''import json
import warnings
import numpy as np
import pandas as pd
import pandapower as pp

warnings.filterwarnings("ignore")

# Read inputs
net = pp.from_json("network.json")
gens = pd.read_csv("generators.csv")
limits = pd.read_csv("limits.csv")
load_profile = pd.read_csv("load_profile.csv")

# Background load at h = 1 (MW)
orig_load = net.load.p_mw.copy()
P0 = orig_load.sum()
Pmax_total = gens.p_max_mw.sum()
assert P0 > 0 and Pmax_total > 0

# Map generators.csv rows to pandapower elements (line/trafo indices follow limits.csv order)
for _, r in gens.iterrows():
    if r.gen_id.startswith("gen_"):
        idx = int(r.gen_id.split("_")[1])
        assert net.gen.loc[idx, "bus"] == r.bus
        assert abs(net.gen.loc[idx, "max_p_mw"] - r.p_max_mw) < 1e-9
    elif r.gen_id.startswith("sgen_"):
        idx = int(r.gen_id.split("_")[1])
        assert net.sgen.loc[idx, "bus"] == r.bus
        assert abs(net.sgen.loc[idx, "max_p_mw"] - r.p_max_mw) < 1e-9
    elif r.gen_id.startswith("ext_grid_"):
        assert net.ext_grid.loc[0, "bus"] == r.bus
        assert abs(net.ext_grid.loc[0, "max_p_mw"] - r.p_max_mw) < 1e-9


def set_generation(alpha):
    """Set rule-A dispatch for all non-slack units.

    The ext_grid is pandapower's slack generator.  We deliberately do not set
    its p_mw directly; because gen + sgen is set to total load minus the
    ext_grid share, the DC power-flow slack injection becomes exactly the
    ext_grid share.
    """
    for _, r in gens.iterrows():
        p = r.p_max_mw * alpha
        if r.gen_id.startswith("gen_"):
            idx = int(r.gen_id.split("_")[1])
            net.gen.loc[idx, "p_mw"] = p
        elif r.gen_id.startswith("sgen_"):
            idx = int(r.gen_id.split("_")[1])
            net.sgen.loc[idx, "p_mw"] = p


def branch_flows(h, D):
    """Return branch MW flows for background level h and data-center power D."""
    net.load.p_mw = orig_load * h
    # data center at pandapower bus 6
    net.load.loc[net.load.bus == 6, "p_mw"] += D

    total_load = P0 * h + D
    alpha = total_load / Pmax_total
    set_generation(alpha)

    pp.rundcpp(net, check_connectivity=False)
    line_flows = net.res_line.p_from_mw.values.copy()
    trafo_flows = net.res_trafo.p_hv_mw.values.copy()
    return np.concatenate([line_flows, trafo_flows])


L = limits.normal_mw.values

# Sensitivity of all branch flows to 1 MW of data-centre power (h = 0, D = 1)
sens = branch_flows(0.0, 1.0)

best = np.inf
binding = None
for _, row in load_profile.iterrows():
    h = float(row.h)
    hour = int(row.hour)

    base = branch_flows(h, 0.0)

    # Largest D satisfying every branch limit for this hour
    D_branch = np.inf
    bind_i = None
    for i in range(len(L)):
        s = sens[i]
        if s > 1e-12:
            cand = (L[i] - base[i]) / s
        elif s < -1e-12:
            cand = (-L[i] - base[i]) / s
        else:
            continue
        if cand < D_branch:
            D_branch = cand
            bind_i = i

    # Rule-A dispatch must not exceed total generator capacity
    D_cap = Pmax_total - h * P0
    D_hour = min(D_branch, D_cap)

    if D_hour < best:
        best = D_hour
        binding = (hour, h, bind_i)

# Numerical validation at the optimal constant D
max_violation = 0.0
for _, row in load_profile.iterrows():
    h = float(row.h)
    fl = branch_flows(h, best)
    max_violation = max(max_violation, float(np.max(np.abs(fl) - L)))
    alpha = (P0 * h + best) / Pmax_total
    assert -1e-9 <= alpha <= 1.0 + 1e-9

print(f"Optimal data-centre power: {best:.12f} MW")
print(f"Binding hour: {binding[0]}, h = {binding[1]}, branch index = {binding[2]} ({limits.branch_id[binding[2]]})")
print(f"Max branch-limit violation at optimum: {max_violation:.3e} MW")

with open("answer.json", "w") as f:
    json.dump({"value": float(best)}, f)
'''
with open('solve.py','w') as f:
    f.write(code)
print('wrote solve.py')
print(open('answer.json').read())
