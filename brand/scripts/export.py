import hacker as h
from hacker import *
F={'volleydata_pfp':(disc(8,13,'a',True),1080),'volleydata_badge':(disc(6,20,'b'),400)}
vb='110 40 780 860'
F['volleydata_mark_on_dark']=(svg(hmark('#FFFFFF',G,K,'c',8,13),vb),1000)
F['volleydata_mark_on_white']=(svg(hmark('#0A0F0D','#00C853',K,'d',8,13),vb),1000)
for n,(s,w) in F.items():
    open(n+'.svg','w').write(s);im=png(s,w)
    (im.convert('RGB') if n.endswith('pfp') else im).save(n+'.png')
