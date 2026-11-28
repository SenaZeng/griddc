import pandapower as pp, numpy as np, pandas as pd, copy, pickle
net = pp.from_json('network.json'); gens=pd.read_csv('generators.csv'); lim=pd.read_csv('limits.csv').set_index('branch_id')
P=gens.p_max_mw.sum(); L=net.load.p_mw.sum()
bids=['line_%d'%i for i in range(len(net.line))]+['trafo_%d'%i for i in range(len(net.trafo))]
def set_dispatch(net,S):
    for e in ['gen','sgen','ext_grid']: net[e].p_mw=0.0
    for _,r in gens.iterrows():
        parts=r.gen_id.split('_'); i=int(parts[-1]); net['_'.join(parts[:-1])].at[i,'p_mw']=r.p_max_mw/P*S
def run(skip,D):
    n=copy.deepcopy(net)
    if skip: k,i=skip.split('_'); n[k].at[int(i),'in_service']=False
    set_dispatch(n,L+D); pp.create_load(n,1,p_mw=D)
    pp.rundcpp(n)
    fl=dict(zip(bids, np.concatenate([n.res_line.p_from_mw.values,n.res_trafo.p_hv_mw.values])))
    return fl, n
coeff=pickle.load(open('coeff.pkl','rb'))
D0=144.8980701100621
for D in [100.0, D0, D0+1.0]:
    fl,n=run('line_8',D)
    print('D=%.4f line_0=%.4f (lim %.3f) line_5=%.3f limit %.3f'%(D,fl['line_0'],168.529,fl['line_5'],197.299))
    # check all limits at this D
    worst = max(((abs(v)-lim.loc[b,'emergency_mw'],b,abs(v)) for b,v in fl.items() if b!='line_8'))
    print('  worst violation (line_8 out):', worst)
    if D==D0:
        for b,v in fl.items():
            l = lim.loc[b,'normal_mw'] if b!='line_8' else None
            if l and abs(v)>l-1e-6: print('   close to normal limit',b,v,l)
# check p_hv vs p_lv for trafos
fl,n=run(None,100.0)
print(n.res_trafo[['p_hv_mw','p_lv_mw']])
