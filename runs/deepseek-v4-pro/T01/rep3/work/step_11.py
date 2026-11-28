import pandapower as pp, pandas as pd

def run(P=0):
    net=pp.from_json('network.json')
    gens=pd.read_csv('generators.csv')
    Pbg=net.load.p_mw.sum(); S=gens.p_max_mw.sum(); alpha=(Pbg+P)/S
    for idx,row in gens.iterrows():
        gid=row.gen_id; pmax=row.p_max_mw; p=pmax*alpha
        if gid.startswith('gen_'):
            i=int(gid.rsplit('_',1)[1]); net.gen.at[i,'p_mw']=p
        elif gid.startswith('sgen_'):
            i=int(gid.rsplit('_',1)[1]); net.sgen.at[i,'p_mw']=p
    if P: pp.create_load(net, bus=8, p_mw=P, q_mvar=0, name='dc')
    pp.rundcpp(net, check_connectivity=False, init='flat')
    print('P',P)
    print(net.res_trafo[['p_hv_mw','p_lv_mw','pl_mw']])
run(0)
run(246.22997500016953)
