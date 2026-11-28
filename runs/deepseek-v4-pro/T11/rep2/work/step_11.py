import pandapower as pp, pandas as pd, numpy as np, warnings, time
warnings.filterwarnings('ignore')
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
base_total = float(net.load.p_mw.sum())
total_max = float(gens.p_max_mw.sum())
base_loads = net.load.p_mw.copy()
h=0.6231; q=158.4
def set_case(net,h,q):
    S=h*base_total+q
    alpha=S/total_max
    net.gen.p_mw=net.gen.max_p_mw*alpha
    net.sgen.p_mw=net.sgen.max_p_mw*alpha
    net.load.p_mw=base_loads*h
    mask=net.load.bus==6
    if mask.any(): net.load.loc[mask,'p_mw'] += q/mask.sum()
def run(net):
    pp.rundcpp(net, trafo_model='pi', calculate_voltage_angles=True, init='flat')
t0=time.time()
for i in range(200):
    set_case(net,h,q)
    run(net)
print('200 runs time', time.time()-t0)
