import json
a = json.load(open('answer.json'))
print(a['value'], len(a['dispatch']))
print(a['dispatch'])