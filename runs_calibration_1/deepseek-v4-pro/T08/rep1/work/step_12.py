import pandapower as pp, pandas as pd, numpy as np

A_line=np.load('A_line.npy'); A_trafo=np.load('A_trafo.npy')
B_line=np.load('B_line.npy'); B_trafo=np.load('B_trafo.npy')
h=pd.read_csv('load_profile.csv')['h'].values
T=len(h)
# optimal values from LP
P=103.09577864583304
d=np.array([0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,11.2196599,25.31890365,25.31890365,0,0,0,0,0])
r=np.array([0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,15.4643668,15.4643668,15.4643668,15.4643668,0])
p=P-d+r
print('p',p)

def run_case(hour_p):
    net=pp.from_json('network.json')
    gens=pd.read_csv('generators.csv')
    sum_max=gens.p_max_mw.sum()
    t=0 # not needed
    # build for all hours? Just one hour t=17 with h=1.0 p=77.776875
    pass

def build_and_run(hour_idx):
    net=pp.from_json('network.json')
    gens=pd.read_csv('generators.csv')
    sum_max=gens.p_max_mw.sum()
    total_load=h[hour_idx]*net.load.p_mw.sum()+p[hour_idx]
    net.gen.drop(net.gen.index, inplace=True)
    net.sgen.drop(net.sgen.index, inplace=True)
    for _,row in gens.iterrows():
        pp.create_sgen(net, row.bus, p_mw=row.p_max_mw/sum_max*total_load, name=row.gen_id)
    net.load['p_mw']=net.load['p_mw']*h[hour_idx]
    pp.create_load(net,22,p_mw=p[hour_idx],name='dc')
    pp.rundcpp(net)
    return net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values

for ti in [0, 5, 9, 16, 17, 19, 23]:
    f_line, f_trafo = build_and_run(ti)
    pred_line=A_line*h[ti]+B_line*p[ti]
    pred_trafo=A_trafo*h[ti]+B_trafo*p[ti]
    print('hour',ti+1,'max line diff', np.max(np.abs(f_line-pred_line)), 'max trafo diff', np.max(np.abs(f_trafo-pred_trafo)))
    # constraints with actual limits
    L=pd.read_csv('limits.csv').normal_mw.values
    f=np.concatenate([f_line,f_trafo])
    print(' min margin actual', (L-np.abs(f)).min(), 'arg', np.argmin(L-np.abs(f)))
