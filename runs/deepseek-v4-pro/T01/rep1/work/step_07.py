import pandapower as pp, pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
Pmax_total = gens['p_max_mw'].sum()
load_total = net.load.p_mw.sum()
pdc = 246.22997500016953
D = load_total + pdc
k = D/Pmax_total
for _, row in gens.iterrows():
    gid=row['gen_id']; p=row['p_max_mw']*k
    if gid.startswith('gen_'):
        net.gen.at[int(gid.split('_')[1]), 'p_mw'] = p
    elif gid.startswith('sgen_'):
        net.sgen.at[int(gid.split('_')[1]), 'p_mw'] = p
pp.rundcpp(net, init='flat')
print('k', k, 'D', D)
print('ext_grid p', net.res_ext_grid.p_mw[0], 'expected', 197*k)
print('sum gen p', net.res_gen.p_mw.sum())
print('sum sgen p', net.res_sgen.p_mw.sum())
print('sum ext', net.res_ext_grid.p_mw.sum())
print('total gen', net.res_gen.p_mw.sum()+net.res_sgen.p_mw.sum()+net.res_ext_grid.p_mw.sum())
print('total load', net.load.p_mw.sum(), 'plus dc', net.load.p_mw.sum()+pdc)
print('gen outputs')
print(net.res_gen[['bus','p_mw']])
print(net.res_sgen[['bus','p_mw']])
# check each p equals max*k
for typ in ['gen','sgen']:
    tab = net.gen if typ=='gen' else net.sgen
    res = net.res_gen if typ=='gen' else net.res_sgen
    for idx,row in tab.iterrows():
        gid=f'{typ}_{idx}'
        maxv = gens.loc[gens.gen_id==gid,'p_max_mw'].values[0]
        if abs(res.at[idx,'p_mw'] - maxv*k)>1e-9:
            print('mismatch', gid, res.at[idx,'p_mw'], maxv*k)
# load bus 8 with dc? DC load not modeled as load; injection at bus8 is -dc? In our net, load at bus 8 is 182.6125; datacenter power is additional load at bus 8. We did NOT add it to net.load. Did we? Wait! We set load_total = net.load.p_mw.sum() for dispatch. But did we add datacenter as a load in net when running pandapower? We did not modify net.load for bus 8 by pdc! We only set generator dispatch with D including pdc. The DC power flow net has loads unchanged (h=1 background). The extra pdc demand is not represented as bus 8 load. But total generation D > load total. Thus ext_grid/slack will not balance? Let's see. We set non-slack gen sum = (total max - 197)*k; slack ext_grid = 197*k, total gen = D. But net loads total = load_total. The excess pdc would appear as an increase at slack bus? Wait pandapower DC enforces bus power balance; if total gen > total load, slack ext_grid adjusts to load - gen? Actually slack P is computed to balance net injections: total non-slack injection (gen - load) plus slack = 0. If we set non-slack gen sum = (3405-197)*k = 3208*k and load=load_total, then slack P = -(non-slack gen - load)? Let's compute: total non-slack gen (gen+sgen) = 3208*k. Total load = load_total. For balance, slack P = load_total - 3208*k (assuming no losses). D = load_total+pdc. k=D/3405. slack = load_total - 3208/3405 D = load_total - (D - 197/3405 D) = load_total - D + 197/3405 D = -pdc + 197/3405 D. That is not equal to 197*k unless pdc=0. Wait earlier with pdc=0 slack was 197*k = 172.06. For pdc>0, if we don't add load at bus 8, slack becomes 197*k - pdc? Let's compute expected. So our previous flows are wrong! We forgot to add datacenter load at bus 8 to net. In pandapower run, the extra demand pdc is not in net.load. We only adjusted total generation to include pdc. The difference appears as lower slack injection and thus net injections incorrect; slack bus injection is not rule A share anymore. So flows computed with pdc not represented properly.

Need correct: When running pandapower, we must add an additional load of pdc at bus 8 (or increase net.load at bus 8). The generation dispatch must equal total load (background + pdc). Then slack injection will be 197*k as desired.

Important! We need fix. Add pdc load to bus 8 in net (or create new load). Then run. Let's redo.

Approach: In pandapower net, set original loads p_mw as given. Add a load at bus 8 with p_mw = pdc, q=0. But there may already be a load at bus 8 (182.6125). We can add another load or modify. Use `pp.create_load(net, bus=8, p_mw=pdc, q_mvar=0, name='datacenter')` each run but repeated would create many. Better use one extra load, update its p_mw; or create and remove. For repeated runs, we can create once and update. Simpler: create load and store index.

But pandapower from_json net includes poly_cost and such; create_load works. We can also modify existing load at bus 8: identify load index for bus 8 and add pdc to its p_mw; but then base loads no longer original. We can do `net.load.loc[net.load.bus==8, 'p_mw'] += pdc`. But each call can create net fresh; okay. We'll use helper that creates a load at bus 8 with p_mw pdc (or none). Need ensure not duplicate. For each function call, create a fresh net and add load with p_mw=pdc.

Let's recompute with datacenter load represented. This will alter flows. Let's test base and sensitivity.<｜end▁of▁thinking｜>

<｜｜DSML｜｜tool_calls>
<｜｜DSML｜｜invoke name="run_python">
<｜｜DSML｜｜parameter name="code" string="true">import pandapower as pp, pandas as pd, numpy as np, warnings, json
warnings.filterwarnings('ignore')
net = pp.from_json('network.json')
gens = pd.read_csv('generators.csv')
limits = pd.read_csv('limits.csv')
Pmax_total = gens['p_max_mw'].sum()
load_total = net.load.p_mw.sum()
cap = Pmax_total - load_total
print('cap', cap)

def build_and_get_signed(pdc):
    net = pp.from_json('network.json')
    # add datacenter load at bus 8
    pp.create_load(net, bus=8, p_mw=pdc, q_mvar=0, name='dc', in_service=True)
    D = load_total + pdc
    k = D/Pmax_total
    for _, row in gens.iterrows():
        gid=row['gen_id']; p=row['p_max_mw']*k
        if gid.startswith('gen_'):
            net.gen.at[int(gid.split('_')[1]), 'p_mw'] = p
        elif gid.startswith('sgen_'):
            net.sgen.at[int(gid.split('_')[1]), 'p_mw'] = p
    pp.rundcpp(net, init='flat')
    signed = {}
    for idx in net.line.index:
        signed[f'line_{idx}'] = net.res_line.at[idx,'p_from_mw']
    for idx in net.trafo.index:
        signed[f'trafo_{idx}'] = net.res_trafo.at[idx,'p_hv_mw']
    return signed, net

s0,_ = build_and_get_signed(0)
s1,net1 = build_and_get_signed(1)
print('ext_grid at 0', _) # oops _ is net0? not needed
# recompute net0 and net1 extras
_, net0 = build_and_get_signed(0)
_, net1 = build_and_get_signed(1)
print('ext0', net0.res_ext_grid.p_mw[0], 'expected', 197*(load_total)/Pmax_total)
print('ext1', net1.res_ext_grid.p_mw[0], 'expected', 197*(load_total+1)/Pmax_total)
print('total load0', net0.load.p_mw.sum())
print('total gen0', net0.res_gen.p_mw.sum()+net0.res_sgen.p_mw.sum()+net0.res_ext_grid.p_mw.sum())

p_low=0.0; p_high=cap
for name, lim in limits.set_index('branch_id')['normal_mw'].items():
    a=s0[name]; b=(s1[name]-s0[name])/1.0
    if abs(b)<1e-12:
        if abs(a)>lim+1e-9: print('infeasible at 0', name, a, lim)
        continue
    lo,hi=sorted([(-lim-a)/b,(lim-a)/b])
    p_low=max(p_low,lo); p_high=min(p_high,hi)
print('interval', p_low, p_high)
p_star=p_high
signed, net = build_and_get_signed(p_star)
viol=[]
for name, lim in limits.set_index('branch_id')['normal_mw'].items():
    f=abs(signed[name])
    if f>lim+1e-7: viol.append((name,f,lim,f-lim))
print('p_star', p_star, 'viol', viol[:20])
bind = [(name, abs(signed[name]), lim) for name, lim in limits.set_index('branch_id')['normal_mw'].items() if abs(abs(signed[name])-lim)<0.1]
print('binding', bind)
# verify ext and gen
D = load_total + p_star; k=D/Pmax_total
print('D',D,'k',k,'ext expected',197*k,'ext actual',net.res_ext_grid.p_mw[0])
print('non-slack gen sum', net.res_gen.p_mw.sum()+net.res_sgen.p_mw.sum(), 'expected', (Pmax_total-197)*k)
# datacenter load present?
print('load bus 8 total', net.load[net.load.bus==8].p_mw.sum())
