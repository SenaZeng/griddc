import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_total = gens['p_max_mw'].sum()
load_total = net.load.p_mw.sum()
print('Pmax_total', Pmax_total, 'load_total', load_total, 'cap', Pmax_total-load_total)

def set_dc_and_run(pdc, print_slack=False):
    D = load_total + pdc
    k = D / Pmax_total
    # set gen (non-slack) and sgen
    for i, row in gens.iterrows():
        gid = row['gen_id']
        p = row['p_max_mw'] * k
        if gid.startswith('gen_'):
            idx = int(gid.split('_')[1])
            net.gen.at[idx, 'p_mw'] = p
        elif gid.startswith('sgen_'):
            idx = int(gid.split('_')[1])
            net.sgen.at[idx, 'p_mw'] = p
        elif gid == 'ext_grid_0':
            # leave slack, don't set
            pass
    pp.rundcpp(net, init='flat', calculate_voltage_angles=True)
    if print_slack:
        print('ext_grid res', net.res_ext_grid[['p_mw']])
    # line flows
    line_flows = []
    for idx, row in net.line.iterrows():
        f = net.res_line.at[idx,'p_from_mw']
        line_flows.append((f'line_{idx}', abs(f)))
    trafo_flows = []
    for idx, row in net.trafo.iterrows():
        f = net.res_trafo.at[idx,'p_hv_mw']
        trafo_flows.append((f'trafo_{idx}', abs(f)))
    return line_flows + trafo_flows

flows0 = set_dc_and_run(0, print_slack=True)
print('base flows')
for name, f in flows0:
    print(name, f)
# compare limits
lim = limits.set_index('branch_id')['normal_mw'].to_dict()
viol = [(name,f,lim[name]) for name,f in flows0 if f > lim[name]+1e-9]
print('viol base', viol)
print('max ratio base', max([f/lim[name] for name,f in flows0]))
