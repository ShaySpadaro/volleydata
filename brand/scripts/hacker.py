import random,sys
from final import *
G,GD,BG,SEAM='#00FF66','#0BA84A','#04210F','#FFFFFF'
def digit(c,x,y,w,h,col,sw):
    if c=='0':return f'<rect x="{x-w/2:.1f}" y="{y-h/2:.1f}" width="{w}" height="{h}" rx="{w/2}" stroke="{col}" stroke-width="{sw}"/>'
    return f'<path d="M{x-w*.42:.1f} {y-h*.28:.1f}L{x+w*.08:.1f} {y-h/2:.1f}V{y+h/2:.1f}M{x-w*.42:.1f} {y+h/2:.1f}H{x+w*.55:.1f}" stroke="{col}" stroke-width="{sw}"/>'
def dball(cx,cy,r,uid,rows,seamw,line):
    rn=random.Random(11);cell=200/rows;h=cell*.66;w=cell*.36;cw=cell*.72;sw=round(cell*.15,2)
    s=''
    n=int(200/cw)+2
    for j in range(rows):
        y=-100+cell*(j+.5)
        for i in range(n):
            x=(i-(n-1)/2)*cw
            if x*x+y*y<(100+cell*.2)**2:
                lit=rn.random()<.72-(x+y)/500
                s+=digit(rn.choice('01'),x,y,w,h,G if lit else GD,sw)
    b=ball(cx,cy,r,BG,line,seamw,uid)
    k=r/100
    dig=f'<g clip-path="url(#b{uid})" fill="none" stroke-linecap="round" stroke-linejoin="round"><g transform="rotate(-14)">{s}</g></g>'
    b=b.replace(f'stroke="{line}" stroke-width="{seamw/k:.2f}"',f'stroke="{BG}" stroke-width="{seamw*2.7/k:.2f}"')
    lines=b[b.index('<g clip-path="url(#b'):b.rindex('</g></g>')]+'</g>'
    b=b[:b.rindex('</g></g>')]+'</g>'+lines.replace(f'stroke="{BG}" stroke-width="{seamw*2.7/k:.2f}"',f'stroke="{SEAM}" stroke-width="{seamw/k:.2f}"')+f'<circle r="{100-seamw/k/2:.2f}" fill="none" stroke="{SEAM}" stroke-width="{seamw/k:.2f}"/></g>'
    return b.replace(f'<circle r="100" fill="{BG}"/>',f'<circle r="100" fill="{BG}"/>'+dig)
def hmark(left,right,line,uid,rows,seamw):
    d='M205 402 L500 806 L795 402'
    return (f'<clipPath id="l{uid}"><rect width="490" height="1000"/></clipPath><clipPath id="r{uid}"><rect x="510" width="490" height="1000"/></clipPath>'
      f'<g fill="none" stroke-width="140" stroke-linecap="round" stroke-linejoin="round"><path clip-path="url(#l{uid})" d="{d}" stroke="{left}"/><path clip-path="url(#r{uid})" d="{d}" stroke="{right}"/></g>'
      +dball(500,282,216,uid,rows,seamw,line))
K='#0A0F0D'
g='<g transform="translate(500 500) scale(.86) translate(-500 -488)">'
def disc(rows,sw,uid,sq=False):
    return svg((f'<rect width="1000" height="1000" fill="{K}"/>' if sq else f'<circle cx="500" cy="500" r="500" fill="{K}"/>')+g+hmark('#FFFFFF',G,K,uid,rows,sw)+'</g>')
if __name__=='__main__':
    S=Image.new('RGB',(1560,760),'#FFFFFF')
    for i,(rows,sw) in enumerate(((11,11),(8,13),(6,20))):
        for n,x,y in((480,20,20),(110,60,560),(76,220,577),(44,340,593)):
            b=png(disc(rows,sw,f'z{i}'),n*3).resize((n,n),Image.LANCZOS);S.paste(b,(i*520+x,y),b)
    S.save('hacker.png')
