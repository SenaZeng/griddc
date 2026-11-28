from decimal import Decimal, getcontext
getcontext().prec=30
F0=Decimal('74.2204923904147')
# sensitivity from Pdc 1
S1=Decimal('0.6508610331248832')
# sensitivity from Pdc 100
S100=(Decimal('139.30659570286394')-F0)/Decimal(100)
lim=Decimal('168.529')
print('S1',S1,'S100',S100)
print('upper S1',(lim-F0)/S1)
print('upper S100',(lim-F0)/S100)
print('diff', (lim-F0)/S1-(lim-F0)/S100)
