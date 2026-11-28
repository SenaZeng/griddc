import numpy as np
d=np.load('ptdf.npz', allow_pickle=True)
cont_ptdfs=d['cont_ptdfs']
cont_pos=d['cont_branch_pos'].astype(int)
for i,cpos in enumerate(cont_pos):
    row=cont_ptdfs[i,cpos,:]
    print(i, d['cont_branch_ids'][i], 'outage row maxabs', np.max(np.abs(row)), 'any nan', np.any(np.isnan(cont_ptdfs[i])))
print('normal any nan', np.any(np.isnan(d['normal_ptdf'])))
