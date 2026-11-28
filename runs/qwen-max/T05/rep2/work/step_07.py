import pandapower as pp, pandas as pd, numpy as np, json, networkx as nx

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); lims = pd.read_csv('limits.csv')
nb = len(net.bus)
bg = np.zeros(nb)
for _, r in net.load.iterrows(): bg[int(r.bus)] += r.p_mw
L = bg.sum(); G = gens.p_max_mw.sum()
gshare = np.zeros(nb)
for _, r in gens.iterrows(): gshare[int(r.bus)] += r.p_max_mw/G
net.gen['p_mw']=0.0; net.sgen['p_mw']=0.0
for b in range(nb):
    if not (net.load.bus==b).any(): pp.create_load(net,bus=b,p_mw=0.,q_mvar=0.)
li = {int(r.bus):i for i,r in net.load.iterrows()}
# check trafo hv/lv orientation vs limits
for _, r in lims.iterrows():
    if r.branch_id.startswith('trafo'):
        i=int(r.branch_id.split('_')[1])
        assert net.trafo.at[i,'hv_bus']==r.from_bus and net.trafo.at[i,'lv_bus']==r.to_bus, r.branch_id
print('trafo orientation OK')

xstar = 106.80738385817932
def run(x, out):
    for _, r in lims.iterrows():
        k,i = r.branch_id.split('_'); i=int(i)
        (net.line if k=='line' else net.trafo).at[i,'in_service'] = (r.branch_id != out)
    D=L+x
    for b in range(nb):
        net.load.at[li[b],'p_mw'] = bg[b]-gshare[b]*D+(x if b==2 else 0.)
    pp.rundcpp(net)
    f={}
    for _, r in lims.iterrows():
        k,i=r.branch_id.split('_'); i=int(i)
        if r.branch_id==out: continue
        f[r.branch_id] = net.res_line.at[i,'p_from_mw'] if k=='line' else net.res_trafo.at[i,'p_hv_mw']
    return f

worst = 0; viol=[]
for out in [None]+list(lims.branch_id):
    if out=='line_9': continue
    f = run(xstar, out)
    for bid, val in f.items():
        lim = lims.set_index('branch_id').at[bid,'normal_mw' if out is None else 'emergency_mw']
        ratio = abs(val)/lim
        worst=max(worst,ratio)
        if ratio > 1+1e-6: viol.append((bid,out,ratio))
print('max ratio at x*:', worst, 'violations:', viol)
f = run(xstar+0.01, 'trafo_0')
print('line_5 at x*+0.01, outage trafo_0:', f['line_5'], 'limit', 189.995)
f = run(xstar, 'trafo_0'); print('line_5 at x*:', f['line_5'])
f = run(xstar, 'line_21'); print('line_5 at x* outage line_21:', f['line_5'])
print(open('answer.json').read())