import pandapower as pp
import pandas as pd
import numpy as np

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
L = net.load.p_mw.sum()  # background
S = gens.p_max_mw.sum()
print('L,S', L, S)
Pdc = 0.0
alpha = (L + Pdc)/S
print('alpha', alpha)

# disable all existing gen, sgen, ext_grid
net.gen.in_service = False
net.sgen.in_service = False
net.ext_grid.in_service = False

# Create sgens for all generators except ext_grid_0 (keep as slack)
# Actually if ext_grid off, no slack. Let's keep ext_grid_0 at bus 12 in service.
# For each row, if gen_id != 'ext_grid_0', add sgen at bus with p_mw = p_max*alpha
ext_rows = gens[gens.gen_id == 'ext_grid_0']
print('ext rows', ext_rows)
for _, row in gens.iterrows():
    if row.gen_id == 'ext_grid_0':
        continue
    # add sgen
    pp.create_sgen(net, bus=row.bus, p_mw=row.p_max_mw*alpha, q_mvar=0, name=row.gen_id, in_service=True)
# add ext_grid at bus12
# already one ext_grid exists in net.ext_grid but we set in_service False; set it True
net.ext_grid.loc[0, 'in_service'] = True
net.ext_grid.loc[0, 'bus'] = int(ext_rows.bus.iloc[0])
net.ext_grid.loc[0, 'max_p_mw'] = float(ext_rows.p_max_mw.iloc[0])
net.ext_grid.loc[0, 'min_p_mw'] = 0.0

# add DC load at bus2
pp.create_load(net, bus=2, p_mw=Pdc, q_mvar=0, name='dc', scaling=1.0, in_service=True)

# maybe ensure load scaling
print('net gen/sgen/ext count', len(net.gen), len(net.sgen), len(net.ext_grid))
try:
    pp.rundcpp(net, trafo_model='pi', check_connectivity=False, init='flat')
    print('converged', net.res_bus)
    print('ext_grid res', net.res_ext_grid)
    print('sgen sum', net.res_sgen.p_mw.sum())
    print('load sum', net.res_load.p_mw.sum())
    print('line flows head')
    print(net.res_line[['p_from_mw','p_to_mw','pl_mw','loading_percent']].head(10))
    print('trafo flows')
    print(net.res_trafo[['p_hv_mw','p_lv_mw','pl_mw','loading_percent']])
except Exception as e:
    print('ERROR', type(e), e)
    import traceback; traceback.print_exc()
