import json
print(open('answer.json').read())
d=json.load(open('answer.json'))
assert set(d)=={'value','rigid_value'}
print(round(d['value'],4), round(d['rigid_value'],4))
import os; print(os.path.exists('solve.py'))
