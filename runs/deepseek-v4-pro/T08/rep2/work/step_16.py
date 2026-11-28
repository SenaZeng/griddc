import pandapower as pp, pandas as pd
net=pp.from_json('network.json')
limits=pd.read_csv('limits.csv')
print('line index from_bus/to_bus match:')
print(net.line[['from_bus','to_bus']].to_string())
print('trafo index:')
print(net.trafo[['hv_bus','lv_bus']].to_string())
# Compare limits for line/trafo with from_bus/to_bus
for i in range(33):
    lf=net.line.at[i,'from_bus']; lt=net.line.at[i,'to_bus']
    row=limits.loc[limits.branch_id==f'line_{i}']
    if not (row.from_bus.iloc[0]==lf and row.to_bus.iloc[0]==lt):
        print('mismatch line', i, lf, lt, row)
for i in range(5):
    hb=net.trafo.at[i,'hv_bus']; lb=net.trafo.at[i,'lv_bus']
    row=limits.loc[limits.branch_id==f'trafo_{i}']
    if not (row.from_bus.iloc[0]==hb and row.to_bus.iloc[0]==lb):
        print('mismatch trafo', i, hb, lb, row)
print('done')
