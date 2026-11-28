import json, numpy as np
print(open('answer.json').read())
d=json.load(open('answer.json'))
assert set(d)=={'value','rigid_value'} and d['value']>=d['rigid_value']>0
import os; print(os.listdir('.'))