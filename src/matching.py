import pandas as pd
from itertools import combinations

def match_pair(a, b, hours_per_company=12, block=3):
    """Maximiza consultas semanales cubiertas, con un bloque diario por empresa.
    a,b: matrices día (0-6) x hora (0-23), demanda semanal promedio.
    """
    if block < 1 or block > 24 or hours_per_company < block:
        raise ValueError('Horas inválidas')
    limit = min(7, hours_per_company // block)
    states = {(0,0):(0, [])}
    for day in range(7):
        options = []
        for m in (a,b):
            options.append([(None,0.)]+[(h,float(m.loc[day,list(range(h,h+block))].sum())) for h in range(25-block)])
        nxt = {}
        for (i,j),(score,rows) in states.items():
            for h,v in options[0]:
                for k,w in options[1]:
                    if h is not None and k is not None and abs(h-k)<block: continue
                    key=(i+int(h is not None),j+int(k is not None))
                    if max(key)>limit: continue
                    val=score+v+w
                    if key not in nxt or val>nxt[key][0]:
                        nxt[key]=(val,rows+[(day,h,k,v,w)])
        states=nxt
    score, rows=states[(limit,limit)]
    return pd.DataFrame(rows,columns=['day','start_a','start_b','covered_a','covered_b'])
