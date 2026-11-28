import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')

net=pp.from_json('network.json')
orig_load=net.load.p_mw.copy()
P0=orig_load.sum()
Pmax=3405.0
limits=pd.read_csv('limits.csv')
lp=pd.read_csv('load_profile.csv')

def run_flows(h,D):
    net.load.p_mw = orig_load*h
    net.load.loc[net.load.bus==6, 'p_mw'] += D
    total = P0*h + D
    alpha = total/Pmax
    net.gen.p_mw = net.gen.max_p_mw.values*alpha
    net.sgen.p_mw = net.sgen.max_p_mw.values*alpha
    pp.rundcpp(net, check_connectivity=False)
    return np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])

sens = run_flows(0.0, 1.0)
L = limits.normal_mw.values
best = np.inf
best_info=None
for _,row in lp.iterrows():
    h=row.h; t=row.hour
    b=run_flows(h,0.0)
    d=np.inf
    for i in range(len(L)):
        s=sens[i]
        if s>1e-12:
            cand=(L[i]-b[i])/s
        elif s<-1e-12:
            cand=(-L[i]-b[i])/s
        else:
            continue
        if cand < d:
            d=cand; bi=i
    d=min(d, Pmax - h*P0)
    if d<best:
        best=d; best_info=(t,h,bi,b[bi],sens[bi],L[bi],d)
print('best D =', repr(best))
print('info', best_info)
print('binding flow at best (calc)', best_info[4] + best_info[6]*best_info[5])
# print base and sens for binding with high precision
t,h,bi,b,s,lim,d=best_info
print('hour',t,'h',h,'branch index',bi,'branch_id',limits.branch_id[bi])
print('b=',repr(b),'s=',repr(s),'L=',repr(lim),'D=',repr(d))
print('flow=', b+s*d)
