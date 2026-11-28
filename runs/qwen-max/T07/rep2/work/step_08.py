import json
Pdc = json.load(open('pdc.json'))['Pdc']
json.dump({"value": round(Pdc, 4)}, open('answer.json','w'))
print(open('answer.json').read())