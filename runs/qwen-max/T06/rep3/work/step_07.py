import json
json.dump({"value": 257.41}, open('answer.json','w'))
print(open('answer.json').read())