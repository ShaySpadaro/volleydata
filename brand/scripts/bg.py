from hacker import *
import random
rn=random.Random(5);W0,H0=1080,1350
s=f'<rect width="{W0}" height="{H0}" fill="#0A0F0D"/><g fill="none" stroke-linecap="round" stroke-linejoin="round">'
cw,ch=21,31
for j in range(-1,H0//ch+2):
    for i in range(-1,W0//cw+2):
        x,y=i*cw+9,j*ch+14
        e=min(x,W0-x,y,H0-y)                      # distance from the edge
        if e<58:
            o=max(0,1-max(e,0)/62)*rn.choice((.25,.4,.55,.8,1))*.62
            if o>.04:s+=f'<g opacity="{o:.2f}">'+digit(rn.choice('01'),x,y,9,18,G,2.6)+'</g>'
s+='</g>'
q=44                                              # frame, open in the middle of each side, with heavy corners
s+=f'<rect x="{q}" y="{q}" width="{W0-2*q}" height="{H0-2*q}" rx="26" fill="#0A0F0D"/>'
s+=f'<rect x="{q}" y="{q}" width="{W0-2*q}" height="{H0-2*q}" rx="26" fill="none" stroke="#0BA84A" stroke-opacity=".55" stroke-width="2"/>'
L=110
for sx,sy,x,y in((1,1,q,q),(-1,1,W0-q,q),(1,-1,q,H0-q),(-1,-1,W0-q,H0-q)):
    s+=f'<path transform="translate({x} {y}) scale({sx} {sy})" d="M0 {L}V26A26 26 0 0 1 26 0H{L}" fill="none" stroke="{G}" stroke-width="8" stroke-linecap="round"/>'
png(svg(s,f'0 0 {W0} {H0}'),1080).convert('RGB').save('/home/claude/volleydata/brand/background.png')
from words import wide
import io
im=png(wide('#FFFFFF',G,K,'q1',None,5,15)[0],1400);im.crop(im.getchannel('A').getbbox()).save('/home/claude/volleydata/brand/volleydata_post.png')
