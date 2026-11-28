import numpy as np, pandas as pd, json
sol=np.load('sol.npy'); gens=pd.read_csv('generators.csv')
vals=np.round(np.clip(sol[:33],0,gens.p_max_mw.values),6)
disp={gid: float(v) for gid,v in zip(gens.gen_id,vals)}
ans={"value": round(float(sol[33]),6), "dispatch": disp}
json.dump(ans, open('answer.json','w'), indent=2)
print(json.dumps(ans,indent=1))
print('sum gens', sum(disp.values()), 'required', 2853.99+ans['value'])
