import json
P = 232.4398792270531
with open('answer.json','w',encoding='utf-8') as f:
    json.dump({'value': P}, f)
print(open('answer.json').read())
