import pandapower as pp, numpy as np, pickle
net0 = pp.from_json('network.json')
from pandapower.topology import create_nxgraph
import networkx as nx
g = create_nxgraph(net0)
print(nx.number_connected_components(g), [sorted(c) for c in nx.connected_components(g)])
print(net0.line.in_service.all(), net0.trafo.in_service.all())
# check x params
print(net0.line[['x_ohm_per_km','length_km','parallel']].head())
print(net0.trafo[['vk_percent','vkr_percent','sn_mva','tap_pos','tap_neutral','tap_step_percent','shift_degree']].to_string())
