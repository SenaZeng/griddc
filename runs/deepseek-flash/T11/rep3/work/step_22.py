import pandapower as pp, numpy as np, pandas as pd, time, json
P=158.4; T=168
ans = json.load(open('answer.json')); d=np.array(ans['d']); r=np.array(ans['r']); x = P-d+r
gen_csv = pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv')
h = pd.read_csv('load_profile.csv').h.values
pmg = gen_csv[gen_csv.gen_id.str.startswith('gen_')].p_max_mw.values
pms = gen_csv[gen_csv.gen_id.str.startswith('sgen_')].p_max_mw.values
PT = gen_csv.p_max_mw.sum(); base=pp.from_json('network.json'); H=base.load.p_mw.sum(); bg=base.load.p_mw.values.copy()
print('x min/max', x.min(), x.max(), 'dc>=0', (x>=0).all())

def run(j):
    net = pp.from_json('network.json')
    mt = np.ones(38,bool)
    if j is not None:
        if j==9: return None
        if j<33: net.line.loc[j,'in_service']=False
        else: net.trafo.loc[j-33,'in_service']=False
        mt[j]=False
    L_lim = lim.normal_mw.values if j is None else lim.emergency_mw.values
    mins=1e18; info=None; gmax=0; worst=[]
    for t in range(T):
        L = h[t]*H + x[t]
        net.gen['p_mw']=pmg*L/PT; net.sgen['p_mw']=pms*L/PT
        net.load['p_mw']=bg*h[t]; net.load.loc[net.load.index[6],'p_mw']=bg[6]*h[t]+x[t]
        pp.rundcpp(net)
        fl = np.concatenate([net.res_line.p_from_mw.values, net.res_trafo.p_hv_mw.values])
        gmax=max(gmax, net.gen.p_mw.max()/net.gen.max_p_mw.max())
        sl = (L_lim-np.abs(fl))[mt]
        k=np.argmin(sl)
        if sl[k]<mins: mins=sl[k]; info=(t,int(np.where(mt)[0][k]))
    return mins, info
t0=time.time()
print('normal', run(None))
res={}
for j in range(38):
    o=run(j)
    if o: res[j]=o
print('time', time.time()-t0)
worst=sorted(res.items(), key=lambda kv: kv[1][0])[:6]
print('tightest contingencies:', [(k,round(v[0],5),v[1]) for k,v in worst])
print('all emergency slacks positive:', all(v[0]>0 for v in res.values()))
print('min slack overall', min(v[0] for v in res.values()))
