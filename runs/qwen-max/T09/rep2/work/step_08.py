import pandapower as pp, numpy as np, pandas as pd, json

net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv'); limits = pd.read_csv('limits.csv')
prof = pd.read_csv('load_profile.csv'); h=prof['h'].values; T=len(h)
total_pmax = gens.p_max_mw.sum(); Ltot = net.load.p_mw.sum()
base_load = net.load.groupby('bus').p_mw.sum()
s = np.load('lp_sol.npz'); P=float(s['P']); dd=s['d']; rr=s['r']; rigid=float(s['rigid'])
dc_idx = pp.create_load(net, bus=0, p_mw=0, q_mvar=0, name='dc')

def run_hour(hval, x):
    tot = hval*Ltot + x
    net.load.p_mw = net.load.bus.map(base_load).fillna(0).values*hval
    net.load.at[dc_idx,'p_mw']=x
    for _,row in gens.iterrows():
        gid=row.gen_id; out=row.p_max_mw/total_pmax*tot
        if gid.startswith('gen_'): net.gen.at[int(gid[4:]),'p_mw']=out
        elif gid.startswith('sgen_'): net.sgen.at[int(gid[5:]),'p_mw']=out
    pp.rundcpp(net)
    f=[]
    for bid in limits.branch_id:
        kind,i = bid.split('_'); i=int(i)
        f.append(net.res_line.at[i,'p_from_mw'] if kind=='line' else net.res_trafo.at[i,'p_hv_mw'])
    return np.array(f)

lim = limits.normal_mw.values
# flexible verification
worst=0; worstinfo=None
for t in range(T):
    x = P-dd[t]+rr[t]
    f = run_hour(h[t], x)
    m = np.max(np.abs(f)-lim)
    if m>worst: worst=m; worstinfo=(t+1, limits.branch_id[np.argmax(np.abs(f)-lim)])
print("flex worst exceedance:", worst, worstinfo)
# rigid verification
worst=0
for t in range(T):
    f = run_hour(h[t], rigid)
    worst=max(worst, np.max(np.abs(f)-lim))
print("rigid worst exceedance:", worst)
print("P flex = %.9f, rigid = %.9f" % (P, rigid))
# binding branch at min-up hour
d2=np.load('sens.npz'); a,b=d2['a'],d2['b']
t=148; ah=a*h[t]
vals=[]
for i in range(len(a)):
    if b[i]>0: vals.append(((lim[i]-ah[i])/b[i], limits.branch_id[i]))
    elif b[i]<0: vals.append(((-lim[i]-ah[i])/b[i], limits.branch_id[i]))
print(sorted(vals)[:3], "h[149]=",h[148])
json.dump({"value": round(P,6), "rigid_value": round(rigid,6)}, open('answer.json','w'))
print(open('answer.json').read())