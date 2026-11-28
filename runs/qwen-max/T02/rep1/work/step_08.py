import json, pandas as pd
ans = json.load(open('answer.json'))
gens = pd.read_csv('generators.csv')
ok = True
for gid, pmax in zip(gens.gen_id, gens.p_max_mw):
    v = ans['dispatch'][gid]
    if v < -1e-9 or v > pmax + 1e-9: ok=False; print('bound issue', gid, v, pmax)
print('bounds ok:', ok)
print('value:', ans['value'])
print('balance:', sum(ans['dispatch'].values()) - ans['value'])
print(json.dumps(ans, indent=1))