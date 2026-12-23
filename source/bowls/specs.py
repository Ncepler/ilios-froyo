"""How each bowl is filled. over: how far the pile mounds above the rim; phi: packing; mu: friction."""
SPECS = {
    'strawberry': dict(bowl='hobnail', over=0.026),
    'mango': dict(bowl='organic', over=0.024),
    'granola': dict(bowl='organic', over=0.026, depth=.016, max=1000, phi=.7),
    'dates': dict(bowl='organic', over=0.02),
    'figs': dict(bowl='organic', over=0.026),
    'kiwi': dict(bowl='organic', over=0.022),
    'blueberries': dict(bowl='organic', over=0.022, shrink=0.99),
    'grapes': dict(bowl='organic', over=0.024, shrink=0.985),
    'honeydew': dict(bowl='organic', over=0.024, shrink=0.985),
    'pineapple': dict(bowl='organic', over=0.024),
    'gummies': dict(bowl='organic', over=0.022, phi=0.62),
    'mms': dict(bowl='organic', over=0.022, shrink=0.99, depth=0.022, max=1100),
    'brownies': dict(bowl='organic', over=0.024),
    'rainbow': dict(bowl='organic', over=0.022),
    'chips': dict(bowl='organic', over=0.022, depth=0.016, max=2200),
    'krispies': dict(bowl='organic', over=0.024),
    'oreo': dict(bowl='organic', over=0.024, depth=0.010, max=1500, phi=.7),
    'cookies': dict(bowl='organic', over=0.024),
    'biscoffbits': dict(bowl='organic', over=0.022, depth=0.022, max=1000),
    'dough': dict(bowl='hobnail', over=0.026),
    'chunks': dict(bowl='organic', over=0.022),
}
for _k, _b in dict(worms='organic', sour='organic', coconut='hobnail', jimmies='organic', sprinkles='organic').items():
    SPECS[_k] = dict(bowl=_b, soft=True)
for _k in ('pistachio', 'nutella', 'biscoff', 'cinnamon'):
    SPECS[_k] = dict(bowl='skillet')
SPECS['raspberry'] = dict(bowl='tray')
