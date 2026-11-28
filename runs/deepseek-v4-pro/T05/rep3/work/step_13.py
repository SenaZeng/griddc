import pandas as pd, numpy as np, pandapower as pp
from pandapower import rundcpp

gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_total = gens.p_max_mw.sum()
net0 = pp.from_json('network.json')
Pload_total = net0.load.p_mw.sum()
load_by_bus = net0.load.groupby('bus')['p_mw'].sum().to_dict()

def build_net(Pdc):
    net=pp.from_json('network.json')
    net.load.drop(net.load.index, inplace=True); net.gen.drop(net.gen.index,inplace=True); net.sgen.drop(net.sgen.index,inplace=True)
    for b,p in load_by_bus.items():
        val=p+(Pdc if b==2 else 0)
        if val!=0: pp.create_load(net,b,p_mw=val,q_mvar=0,name=f'load_{b}')
    totalP=Pload_total+Pdc
    for _,g in gens.iterrows():
        pg=g.p_max_mw*totalP/Pmax_total
        if pg!=0: pp.create_gen(net,int(g.bus),p_mw=pg,vm_pu=1.02,name=str(g.gen_id))
    return net

def gf(net, model):
    rundcpp(net, trafo_model=model, check_connectivity=False, init='flat')
    return net.res_line.p_from_mw.values.copy(), net.res_trafo.p_hv_mw.values.copy()

for model in ['t','pi']:
    print('\nmodel', model)
    for Pdc in [0, 106.807384]:
        net=build_net(Pdc); lf,tf=gf(net, model)
        print('Pdc',Pdc,'line_5',lf[5], 'trafo_0', tf[0], 'line_9', lf[9])
