import json
answer={'value': 257.41025}
with open('answer.json','w') as f: json.dump(answer,f)
print(open('answer.json').read())