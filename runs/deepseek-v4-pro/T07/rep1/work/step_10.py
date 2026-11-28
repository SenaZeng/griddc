import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
net=pp.from_json('network.json')
orig_load=net.load.p_mw.copy(); P0=orig_load.sum(); Pmax=3405.0
limits=pd.read_csv('limits.csv'); lp=pd.read_csv('load_profile.csv')
Dmax=232.4398792270531
if not ((net.sgen.bus==12)&(net.sgen.name=='ext_grid_share')).any():
    pp.create_sgen(net,12,p_mw=0,name='ext_grid_share',max_p_mw=197,min_p_mw=0,controllable=False)
def run(h,D):
    net.load.p_mw=orig_load*h
    net.load.loc[net.load.bus==6,'p_mw'] += D
    alpha=(P0*h+D)/Pmax
    net.gen.p_mw=net.gen.max_p_mw.values*alpha
    net.sgen.p_mw=net.sgen.max_p_mw.values*alpha
    net.sgen.loc[(net.sgen.bus==12)&(net.sgen.name=='ext_grid_share'),'p_mw']=197*alpha
    pp.rundcpp(net,check_connectivity=False)
    return np.concatenate([net.res_line.p_from_mw.values,net.res_trafo.p_hv_mw.values])
for eps in [1e-6,1e-4,1e-2]:
    bad=[]
    maxv=0
    for _,row in lp.iterrows():
        f=run(row.h,Dmax+eps)
        v=np.max(np.abs(f)-limits.normal_mw.values)
        maxv=max(maxv,v)
        if v>1e-8: bad.append((row.hour,v,np.argmax(np.abs(f)-limits.normal_mw.values)))
    print('eps',eps,'maxv',maxv,'first bad',bad[:3])
