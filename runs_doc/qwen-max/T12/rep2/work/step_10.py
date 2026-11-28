import json
alpha = 0.05667611290771028
json.dump({"value": round(alpha, 10)}, open('answer.json','w'))
print(open('answer.json').read())