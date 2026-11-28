import pandapower as pp, pandas as pd, numpy as np
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
x = np.load('opt_x.npy')
Pdc = float(x[0]); p = x[1:]
pp.create_load(net, bus=8, p_mw=Pdc, q_mvar=0.0, name='datacenter')
for i,row in gens.iterrows():
    gid=row.gen_id; val=float(p[i])
    if gid.startswith('gen_'):
        net.gen.at[int(gid.split('_')[1]),'p_mw']=val
    elif gid.startswith('sgen_'):
        net.sgen.at[int(gid.split('_')[1]),'p_mw']=val
# default rundcpp
pp.rundcpp(net)
flows = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
norm = limits.normal_mw.values
print('default trafo_model=t')
print('ext_grid', net.res_ext_grid.p_mw.values)
print('violations count', np.sum(np.abs(flows)>norm+1e-5))
for k in range(len(norm)):
    if abs(abs(flows[k])-norm[k])<0.01 or abs(flows[k])>norm[k]+1e-5:
        print(k, limits.branch_id[k], flows[k], norm[k], abs(flows[k])-norm[k])
print('max abs flow', np.max(np.abs(flows)))
# Compare flows pi vs t
pp.rundcpp(net, trafo_model='pi')
flows_pi = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
print('max diff flows pi vs t', np.max(np.abs(flows-flows_pi)))
print('diff trafo', flows[33:]-flows_pi[33:])
