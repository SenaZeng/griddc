import pickle, numpy as np, json
d = pickle.load(open('model.pkl','rb'))
data, L, G, lims, branch_ids, scenarios = d['data'], d['L'], d['G'], d['lims'], d['branch_ids'], d['scenarios']
norm = {r.branch_id: r.normal_mw for _, r in lims.iterrows()}
emer = {r.branch_id: r.emergency_mw for _, r in lims.iterrows()}

cons = []  # (branch, outage, a, b, lim)
for out in scenarios:
    for bid in branch_ids:
        if bid == out: continue
        a, b = data[out][bid]
        lim = norm[bid] if out is None else emer[bid]
        cons.append((bid, out, a, b, lim))

eps = 1e-9
ubs = []
for bid, out, a, b, lim in cons:
    if abs(b) > eps:
        ub = (lim - np.sign(b)*a)/abs(b)
        ubs.append((ub, bid, out))
    else:
        if abs(a) > lim + 1e-6:
            print('INFEASIBLE at x=0:', bid, out, a, lim)
ubs.sort()
x_adq = G - L
print('adequacy bound:', x_adq)
print('tightest 12 bounds:')
for ub, bid, out in ubs[:12]:
    print(f'{ub:.6f}  {bid}  outage={out}')
xstar = min(x_adq, ubs[0][0])
print('x* =', xstar)

binding = []
for bid, out, a, b, lim in cons:
    f = a + b*xstar
    ratio = abs(f)/lim
    if ratio >= 0.999 - 1e-9:
        binding.append((bid, out, ratio, f, lim))
print('binding constraints:')
for bid, out, ratio, f, lim in binding:
    print(f'{bid} outage={out} ratio={ratio:.8f} flow={f:.4f} lim={lim}')
adq_ratio = (L + xstar)/G
print('adequacy ratio:', adq_ratio)

ans = {'constraints': [{'branch': bid, 'outage': out} for bid, out, *_ in binding]}
if adq_ratio >= 0.999 - 1e-9:
    ans['constraints'].append({'branch': 'generation_adequacy', 'outage': None})
print(json.dumps(ans, indent=1))
json.dump(ans, open('answer.json','w'), indent=1)