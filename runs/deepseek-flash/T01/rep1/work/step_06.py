import pandapower as pp, pandas as pd, numpy as np, json

net = pp.from_json('network.json')
gen = pd.read_csv('generators.csv')
lim = pd.read_csv('limits.csv')
L = net.load.p_mw.sum()
Ptot = gen.p_max_mw.sum()
pmax_bus = gen.groupby('bus').p_max_mw.sum()

def build(D):
    n = pp.from_json('network.json')
    n.load.drop(n.load.index, inplace=True)
    n.sgen.drop(n.sgen.index, inplace=True)
    n.gen.drop(n.gen.index, inplace=True)
    inj = {b:0.0 for b in n.bus.index}
    for b,p in net.load.groupby('bus').p_mw.sum().items():
        inj[b] -= p
    for b,p in pmax_bus.items():
        inj[b] += p*(L+D)/Ptot
    inj[8] -= D
    for b,v in inj.items():
        if abs(v)>1e-12:
            pp.create_sgen(n, b, -v)
    pp.rundcpp(n)
    return n

n0 = build(0.0)
n1 = build(1.0)
print("ext p", n0.res_ext_grid.p_mw.values, n1.res_ext_grid.p_mw.values)
f0 = np.concatenate([n0.res_line.p_from_mw.values, n0.res_trafo.p_hv_mw.values])
f1 = np.concatenate([n1.res_line.p_from_mw.values, n1.res_trafo.p_hv_mw.values]) - f0
branch = list(net.line.index)+list(net.trafo.index)
labels = [f"line_{i}" for i in net.line.index] + [f"trafo_{i}" for i in net.trafo.index]
df = pd.DataFrame({'br':labels,'f0':f0,'f1':f1})
df['lim'] = df.br.map(dict(zip(lim.branch_id, lim.normal_mw)))
df['ok0'] = df.f0.abs()<=df.lim+1e-9
print(df.to_string())
# max D
Ds=[]
for r in df.itertuples():
    for sgn in (1,-1):
        # |f0 + D*f1| <= lim
        # f0 + D*f1 <= lim -> D <= (lim-f0)/f1
        if abs(r.f1)>1e-12:
            Ds.append(((r.lim - r.f0)/r.f1, f"{r.br} upper"))
            Ds.append(((-r.lim - r.f0)/r.f1, f"{r.br} lower"))
pos = [d for d in Ds if d[0]>0]
print("min positive bound:", min(pos))
print(sorted(pos)[:6])
print("negative bounds max:", max([d for d in Ds if d[0]<=0]))