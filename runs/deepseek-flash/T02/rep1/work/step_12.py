import json
a=json.load(open('answer.json'))
print(a['value'], len(a['dispatch']), sum(a['dispatch'].values()))
