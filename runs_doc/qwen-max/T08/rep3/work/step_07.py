import numpy as np, pandas as pd, pandapower as pp, json
gens = pd.read_csv('generators.csv'); limits = pd.read_csv('limits.csv'); prof = pd.read_csv('load_profile.csv')
C = gens.p_max_mw.sum()
sol = json.load(open('flex_solution.json'))
P = sol['P']; p = sol['p']

def check(t, pval):
    net = pp.from_json('network.json')
    ratio = (net.load.p_mw.sum()*prof.h[t] + pval)/C
    for _, r in gens.iterrows():
        kind, i = r.gen_id.rsplit('_',1); i=int(i); out = r.p_max_mw*ratio
        if kind=='gen': net.gen.at[i,'p_mw']=out
        elif kind=='sgen': net.sgen.at[i,'p_mw']=out
        else:
            pp.create_sgen(net, bus=r.bus, p_mw=out); net.ext_grid.at[i,'p_mw']=0
    net.load.scaling = prof.h[t]
    pp.create_load(net, bus=22, p_mw=pval)
    pp.rundcpp(net)
    worst = 0; wb=None
    for _, r in limits.iterrows():
        kind, i = r.branch_id.rsplit('_',1); i=int(i)
        v = abs(net.res_line.at[i,'p_from_mw']) if kind=='line' else abs(net.res_trafo.at[i,'p_hv_mw'])
        ld = v/r.normal_mw
        if ld>worst: worst=ld; wb=r.branch_id
    return worst, wb

# flexible: all hours at planned p_t
w = [check(t, p[t]) for t in range(24)]
print('flex max loading:', max(x[0] for x in w), 'at hour', int(np.argmax([x[0] for x in w]))+1)
# rigid at 77.776875
rigid = 77.77687500004072
w2 = [check(t, rigid) for t in range(24)]
print('rigid max loading:', max(x[0] for x in w2))
# slightly above rigid should violate
print('rigid+0.01 hour18:', check(17, rigid+0.01))
# slightly above flex P: re-solve LP with P fixed higher -> infeasible; just confirm binding hour18 at 0.7P? 
print('flex P*0.7 =', 0.7*P, 'hi18 =', 77.776875)
ans = {"value": round(P,4), "rigid_value": round(rigid,4)}
json.dump(ans, open('answer.json','w'))
print(ans)