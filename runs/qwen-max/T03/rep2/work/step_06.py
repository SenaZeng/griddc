import json, pandas as pd
print(open('answer.json').read())
rec = pd.read_csv('constraint_records.csv')
# show the binding constraint details
print(rec[(rec.branch=='line_0') & (rec.outage=='line_8')])
# top tightest constraints
rec['hi'] = rec.hi
print(rec.nsmallest(5,'hi')[['branch','outage','a','b','M','hi']])