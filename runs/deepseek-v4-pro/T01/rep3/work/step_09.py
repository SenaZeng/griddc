import pandapower as pp, pandas as pd, numpy as np, json

# compute sensitivities with smaller delta and exact Pmax
def run_flows(Pdc=0.0):
    net = pp.from_json('network.json')
    gens = pd.read_csv('generators.csv')
    Pbg = net.load.p_mw.sum()
    S = gens.p_max_mw.sum()
    alpha = (Pbg + Pdc)/S
    for idx, row in gens.iterrows():
        gid = row.gen_id
        pmax = row.p_max_mw
        p = pmax*alpha
        if gid.startswith('gen_'):
            i = int(gid.rsplit('_',1)[1])
            net.gen.at[i, 'p_mw'] = p
        elif gid.startswith('sgen_'):
            i = int(gid.rsplit('_',1)[1])
            net.sgen.at[i, 'p_mw'] = p
        elif gid.startswith('ext_grid_'):
            pass
    if Pdc != 0:
        pp.create_load(net, bus=8, p_mw=Pdc, q_mvar=0, name='dc')
    pp.rundcpp(net, check_connectivity=False, init='flat')
    return net.res_line['p_from_mw'].values.copy(), net.res_trafo['p_hv_mw'].values.copy()

l0, t0 = run_flows(0.0)
l1, t1 = run_flows(1.0)
s_line = (l1 - l0)
s_trafo = (t1 - t0)
limits = pd.read_csv('limits.csv')
# compute upper bound for each branch
Pmax = 1e18
bind = None
for idx,row in limits.iterrows():
    bid=row.branch_id; L=row.normal_mw
    if bid.startswith('line_'):
        i=int(bid.rsplit('_',1)[1]); f0=l0[i]; s=s_line[i]
    else:
        i=int(bid.rsplit('_',1)[1]); f0=t0[i]; s=s_trafo[i]
    if abs(s)<1e-14:
        if abs(f0)>L+1e-8:
            print('base infeasible',bid,f0,L); raise SystemExit
        continue
    # |f0+sP| <= L -> P in [lo,hi]
    lo=( -L - f0)/s
    hi=(  L - f0)/s
    if lo>hi: lo,hi=hi,lo
    lo=max(0.0,lo)
    if hi < lo - 1e-9:
        print('no feasible',bid,f0,s,L,lo,hi)
    if hi < Pmax:
        Pmax=hi; bind=bid
print('Pmax', Pmax, 'bind', bind)
Pgen_bound = 3405.0 - 2973.975
print('gen bound', Pgen_bound)
P_final = min(Pmax, Pgen_bound)
print('P_final', P_final)

# validate at P_final
l,t = run_flows(P_final)
ok=True
for idx,row in limits.iterrows():
    bid=row.branch_id; L=row.normal_mw
    if bid.startswith('line_'):
        i=int(bid.rsplit('_',1)[1]); f=l[i]
    else:
        i=int(bid.rsplit('_',1)[1]); f=t[i]
    if abs(f) > L + 1e-6:
        print('VIOLATION', bid, f, L, abs(f)-L)
        ok=False
    if bid==bind:
        print('bind branch', bid, 'flow', f, 'limit', L)
print('all ok', ok)
# check generation output and bounds
net=pp.from_json('network.json')
gens=pd.read_csv('generators.csv')
alpha=(net.load.p_mw.sum()+P_final)/gens.p_max_mw.sum()
print('alpha',alpha)
for idx,row in gens.iterrows():
    pmax=row.p_max_mw; p=pmax*alpha
    if p < -1e-9 or p > pmax+1e-9:
        print('gen bound violation', row.gen_id, p, pmax)
print('ext share', gens.loc[gens.gen_id=='ext_grid_0','p_max_mw'].iloc[0]*alpha)
