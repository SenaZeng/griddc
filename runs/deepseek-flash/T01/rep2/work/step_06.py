import pandapower as pp, pandas as pd, numpy as np, json

net0 = pp.from_json('network.json')
h = 1.0
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_sum = gens.p_max_mw.sum()
L = h*net0.load.p_mw.sum()
idx8 = net0.load.index[net0.load.bus==8][0]

def solve(x):
    net = pp.from_json('network.json')
    net.load['p_mw'] = h*net.load.p_mw.values
    net.load.at[idx8,'p_mw'] += x
    fac = (L + x)/Pmax_sum
    for _, r in gens.iterrows():
        gid = r.gen_id; p = r.p_max_mw*fac
        if gid.startswith('gen_'):
            net.gen.at[int(gid.split('_')[1]), 'p_mw'] = p
        elif gid.startswith('sgen_'):
            net.sgen.at[int(gid.split('_')[1]), 'p_mw'] = p
    pp.rundcpp(net, check_connectivity=False)
    flows = {}
    for i in range(len(net.line)): flows[f'line_{i}']=net.res_line.p_from_mw.values[i]
    for i in range(len(net.trafo)): flows[f'trafo_{i}']=net.res_trafo.p_hv_mw.values[i]
    return flows, net

f0,_ = solve(0.0)
f1,n1 = solve(1.0)
print("ext expected", 197*(L+1)/Pmax_sum, "got", n1.res_ext_grid.p_mw.values)

rows=[]
lo, hi = 0.0, np.inf
for _, r in limits.iterrows():
    b=r.branch_id; lim=r.normal_mw
    a=f0[b]; d=f1[b]-f0[b]
    # |a+d x| <= lim
    if abs(d)<1e-12:
        ok = abs(a)<=lim
        blo, bhi = -np.inf, np.inf
    else:
        x1=(-lim-a)/d; x2=(lim-a)/d
        blo,bhi = min(x1,x2), max(x1,x2)
    rows.append((b,a,d,lim,blo,bhi))
    lo=max(lo,blo); hi=min(hi,bhi)
    print(f"{b:9s} f0={a:9.3f} d={d:8.4f} lim={lim:8.3f} x in [{blo:9.3f},{bhi:9.3f}]")
print("FEASIBLE x range:", lo, hi)
