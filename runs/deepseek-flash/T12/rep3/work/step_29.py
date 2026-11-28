import json
json.dump({"value": round(0.05667611290773882, 6)}, open('answer.json','w'))
print(open('answer.json').read())
