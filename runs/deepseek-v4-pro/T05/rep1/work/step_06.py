import pandapower as pp
import pandas as pd
import numpy as np
import networkx as nx

limits = pd.read_csv('limits.csv')
gens = pd.read_csv('generators.csv')
base_net = pp.from_json('network.json')
L = base_net.load.p_mw.sum()
S = gens.p_max_mw.sum()

# prepare branch data
branch_list = []
for _, r in limits.iterrows():
    branch_list.append((r.branch_id, r.from_bus, r.to_bus, r.normal_mw, r.emergency_mw))
# graph
G = nx.Graph(); G.add_nodes_from(range(24))
for _,r in limits.iterrows(): G.add_edge(r.from_bus, r.to_bus)
# outages considered (removing edge leaves connected)
outage_considered = [b for b in branch_list if b[0] != 'line_9']  # line_9 bridge; generic use G check later

# mapping branch id to type/index
# net.line index from line_i; net.trafo index from trafo_i

def build_net(Pdc):
    net = pp.from_json('network.json')
    # disable all existing gen/sgen/ext_grid
    net.gen.in_service = False
    net.sgen.in_service = False
    net.ext_grid.in_service = False
    alpha = (L + Pdc)/S
    # create sgens for all except ext_grid_0
    for _, row in gens.iterrows():
        if row.gen_id == 'ext_grid_0':
            continue
        pp.create_sgen(net, bus=int(row.bus), p_mw=float(row.p_max_mw)*alpha, q_mvar=0, name=row.gen_id, in_service=True)
    # ext_grid slack at bus 12
    ext = gens[gens.gen_id=='ext_grid_0'].iloc[0]
    net.ext_grid.loc[0, 'in_service'] = True
    net.ext_grid.loc[0, 'bus'] = int(ext.bus)
    net.ext_grid.loc[0, 'max_p_mw'] = float(ext.p_max_mw)
    net.ext_grid.loc[0, 'min_p_mw'] = 0.0
    # DC load
    pp.create_load(net, bus=2, p_mw=Pdc, q_mvar=0, name='dc', scaling=1.0, in_service=True)
    return net

def branch_flow(net, bid):
    if bid.startswith('line_'):
        idx = int(bid.split('_')[1])
        return net.res_line.loc[idx, 'p_from_mw']
    elif bid.startswith('trafo_'):
        idx = int(bid.split('_')[1])
        return net.res_trafo.loc[idx, 'p_hv_mw']
    else:
        raise ValueError(bid)

def set_outage(net, bid):
    if bid.startswith('line_'):
        idx = int(bid.split('_')[1])
        net.line.loc[idx, 'in_service'] = False
    elif bid.startswith('trafo_'):
        idx = int(bid.split('_')[1])
        net.trafo.loc[idx, 'in_service'] = False
    else:
        raise ValueError(bid)

def check(Pdc, verbose=False):
    net = build_net(Pdc)
    try:
        pp.rundcpp(net, trafo_model='pi', check_connectivity=False, init='flat')
    except Exception as e:
        return False, [('run_error_normal', str(e))]
    viol = []
    for bid, fb, tb, nlim, elim in branch_list:
        f = branch_flow(net, bid)
        if abs(f) > nlim + 1e-7:
            viol.append((bid, None, f, nlim, 'normal'))
    # N-1
    for bid_out, fb_out, tb_out, nlim_out, elim_out in branch_list:
        # check connectivity after removing this branch
        H = G.copy(); H.remove_edge(fb_out, tb_out)
        if not nx.is_connected(H):
            continue
        net2 = build_net(Pdc)
        set_outage(net2, bid_out)
        try:
            pp.rundcpp(net2, trafo_model='pi', check_connectivity=False, init='flat')
        except Exception as e:
            return False, [('run_error_outage', bid_out, str(e))]
        for bid, fb, tb, nlim, elim in branch_list:
            if bid == bid_out:
                continue
            f = branch_flow(net2, bid)
            if abs(f) > elim + 1e-7:
                viol.append((bid, bid_out, f, elim, 'n1'))
    if verbose and viol:
        print('Pdc', Pdc, 'violations', len(viol))
        for v in viol[:20]: print(' ', v)
    return len(viol)==0, viol

for Pdc in [0, 100, 673.275]:
    ok, viol = check(Pdc, verbose=True)
    print('Pdc', Pdc, 'ok', ok, 'numviol', len(viol))
