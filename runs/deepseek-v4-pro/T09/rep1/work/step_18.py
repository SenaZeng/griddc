import pandapower as pp, pandas as pd, numpy as np
net=pp.from_json('network.json')
gen_df=pd.read_csv('generators.csv')
Gtot=gen_df.p_max_mw.sum(); G_bus=gen_df.groupby('bus').p_max_mw.sum()
Lh=net.load.groupby('bus').p_mw.sum().sum()

def build(h=1.0, dc=0.0):
    n=net.deepcopy()
    for idx in n.load.index:
        n.load.at[idx,'p_mw']=n.load.at[idx,'p_mw']*h; n.load.at[idx,'q_mvar']=0
    for idx in n.gen.index:
        n.gen.at[idx,'p_mw']=0; n.gen.at[idx,'vm_pu']=1.0
    for idx in n.sgen.index:
        n.sgen.at[idx,'p_mw']=0; n.sgen.at[idx,'q_mvar']=0
    n.ext_grid.at[0,'vm_pu']=1.0
    if dc!=0: pp.create_load(n,0,p_mw=dc,q_mvar=0)
    total=Lh*h+dc
    for bus,gmax in G_bus.items():
        pp.create_gen(n,bus,p_mw=gmax*total/Gtot,max_p_mw=gmax,min_p_mw=0,vm_pu=1.0,slack=False)
    return n
n=build(0.0,1.0)
pp.rundcpp(n, init='flat')
ppc=n._ppc
print('ppc keys', ppc.keys())
print('baseMVA', ppc['baseMVA'])
print('bus shape', ppc['bus'].shape)
print(ppc['bus'][:3])
print('branch shape', ppc['branch'].shape)
print(ppc['branch'][:5])
# pypower makeBdc maybe
try:
    from pandapower.pypower.makeBdc import makeBdc
    Bbus, Bf, Pbusinj, Pfinj = makeBdc(ppc['baseMVA'], ppc['bus'], ppc['branch'])
    print('Bbus shape', Bbus.shape, 'Bf shape', Bf.shape)
    # solve Bbus with slack? 
except Exception as e:
    print('makeBdc err', e)
    try:
        from pandapower.pf.makeBdc import makeBdc
        Bbus,Bf,Pbusinj,Pfinj=makeBdc(ppc['baseMVA'], ppc['bus'], ppc['branch'])
        print('ok2', Bbus.shape)
    except Exception as e2:
        print('err2', e2)
