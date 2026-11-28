import json
json.dump({"value": 144.8981}, open('answer.json','w'))
print(open('answer.json').read())