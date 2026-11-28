import pandapower as pp, pandas as pd, numpy as np, json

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
    line_f = net.res_line['p_from_mw'].values.copy()
    trafo_f = net.res_trafo['p_hv_mw'].values.copy()
    return line_f, trafo_f

l0, t0 = run_flows(0.0)
l1, t1 = run_flows(100.0)
s_line = (l1 - l0)/100.0
s_trafo = (t1 - t0)/100.0
print('line base and sens:')
for i,(f,s) in enumerate(zip(l0,s_line)):
    print(i, f, s)
print('trafo base and sens:')
for i,(f,s) in enumerate(zip(t0,s_trafo)):
    print(i, f, s)
# constraints
limits = pd.read_csv('limits.csv')
max_P = 1e9
bind = None
for idx,row in limits.iterrows():
    bid=row.branch_id
    L=row.normal_mw
    if bid.startswith('line_'):
        i=int(bid.rsplit('_',1)[1])
        f0=l0[i]; s=s_line[i]
    else:
        i=int(bid.rsplit('_',1)[1])
        f0=t0[i]; s=s_trafo[i]
    # solve |f0+sP|<=L for P>=0
    candidates=[1e9]
    if abs(s)<1e-12:
        if abs(f0)>L+1e-9:
            candidates=[-1]
    else:
        # f0+sP <= L => P <= (L-f0)/s if s>0 else >=
        # f0+sP >= -L => sP >= -L-f0
        if s>0:
            hi=(L-f0)/s
            lo=(-L-f0)/s
        else:
            hi=(-L-f0)/s  # since divide neg flips? Let's use general
            lo=(L-f0)/s
        # Actually for s>0: P<= (L-f0)/s; P>= (-L-f0)/s. for s<0: P>= (L-f0)/s? Let's not; use intervals
        # solve manually below
    # general interval
    intervals=[]
    if abs(s)>1e-12:
        root1=(L-f0)/s
        root2=(-L-f0)/s
        low=min(root1,root2); high=max(root1,root2)
        # need f between -L and L; linear in P, set where between roots if coefficient? Actually if s>0 f increasing, valid between root2 and root1? Let's compute by testing.
    # simpler brute robust
    if abs(s)>1e-12:
        root1=(L-f0)/s
        root2=(-L-f0)/s
        lo=min(root1,root2); hi=max(root1,root2)
        # Need sign of s. Test midpoint.
        mid=(lo+hi)/2
        if abs(f0+s*mid) <= L+1e-9:
            # valid between lo and hi
            pass
        else:
            # valid outside [lo,hi] => for P>=0, if hi<0 maybe no; if lo>0 and valid outside... But if s>0 f increases; valid between roots always. Since abs(f)<=L is interval always? Actually |linear|<=L gives closed interval [lower root, upper root]. Always between roots. Test should true. But numerical.
            pass
        feasible_low=max(0.0, lo)
        feasible_high=hi
        if feasible_high < feasible_low - 1e-9:
            print('no feasible for',bid, f0,s,L,lo,hi)
            max_P=min(max_P, -1)
        else:
            # P upper bound feasible_high
            if feasible_high < max_P:
                max_P=feasible_high
                bind=bid
    else:
        if abs(f0)>L+1e-9:
            print('infeasible base',bid,f0,L)
            max_P=-1
    if abs(f0)>L+1e-9:
        print('base violation?',bid,f0,L)
print('max_P from limits', max_P, 'bind', bind)
print('gen cap bound', 3405.0-2973.975)
