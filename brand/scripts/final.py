import cairosvg,io,math
from PIL import Image,ImageDraw
Y,I,W='#FFC72C','#111827','#FFFFFF'
def bez(p,n=24):
    return [tuple((1-t)**3*p[0][k]+3*(1-t)**2*t*p[1][k]+3*(1-t)*t*t*p[2][k]+t**3*p[3][k] for k in(0,1)) for t in[i/n for i in range(n+1)]]
rot=lambda P,a:[(x*math.cos(a)-y*math.sin(a),x*math.sin(a)+y*math.cos(a)) for x,y in P]
seam=bez([(0,0),(4,-46),(34,-88),(84,-112)])
pts=lambda P:' '.join(f'{x:.2f},{y:.2f}' for x,y in P)
def ball(cx,cy,r,fill,line,sw,uid):
    k=r/100;s=f'<g transform="translate({cx} {cy}) rotate(14) scale({k})"><defs><clipPath id="b{uid}"><circle r="100"/></clipPath>'
    body=''
    for i in range(3):
        a=math.radians(120*i);A=rot(seam,a);B=rot(seam,a+math.radians(120))
        # the panel between one seam and the next, with one line running parallel to its first seam
        a0=math.atan2(A[-1][1],A[-1][0]);a1=math.atan2(B[-1][1],B[-1][0])
        while a1<a0:a1+=2*math.pi
        arc=[(160*math.cos(a0+(a1-a0)*j/12),160*math.sin(a0+(a1-a0)*j/12)) for j in range(13)]
        s+=f'<clipPath id="p{uid}{i}"><polygon points="{pts(A+arc+B[::-1])}"/></clipPath>'
        dx,dy=rot([(36,30)],a)[0];off=[(x+dx,y+dy) for x,y in A];off=[(off[0][0]-(off[2][0]-off[0][0])*4,off[0][1]-(off[2][1]-off[0][1])*4)]+off
        body+=f'<g clip-path="url(#p{uid}{i})"><polyline points="{pts(off)}"/></g><polyline points="{pts(A)}"/>'
    return s+f'</defs><circle r="100" fill="{fill}"/><g clip-path="url(#b{uid})" fill="none" stroke="{line}" stroke-width="{sw/k:.2f}" stroke-linecap="round" stroke-linejoin="round">{body}</g></g>'
def mark(left,right,bfill,bline,uid):
    d='M212 372 L500 786 L788 372'
    return (f'<clipPath id="l{uid}"><rect width="490" height="1000"/></clipPath><clipPath id="r{uid}"><rect x="510" width="490" height="1000"/></clipPath>'
      f'<g fill="none" stroke-width="146" stroke-linecap="round" stroke-linejoin="round"><path clip-path="url(#l{uid})" d="{d}" stroke="{left}"/><path clip-path="url(#r{uid})" d="{d}" stroke="{right}"/></g>'
      +ball(500,316,160,bfill,bline,14,uid))
def svg(body,vb='0 0 1000 1000'):return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}">{body}</svg>'
def png(s,n):return Image.open(io.BytesIO(cairosvg.svg2png(bytestring=s.encode(),output_width=n))).convert('RGBA')
g='<g transform="translate(500 500) scale(.88) translate(-500 -492)">'
pfp=svg(f'<rect width="1000" height="1000" fill="{I}"/>{g}{mark(W,Y,W,I,"a")}</g>')
light=svg(mark(I,Y,I,W,'b'),'110 120 780 760');dark=svg(mark(W,Y,W,I,'c'),'110 120 780 760')
badge=svg(f'<circle cx="500" cy="500" r="500" fill="{I}"/>{g}{mark(W,Y,W,I,"d")}</g>')
for n,s in(('volleydata_pfp',pfp),('volleydata_mark_on_white',light),('volleydata_mark_on_dark',dark),('volleydata_badge',badge)):open(n+'.svg','w').write(s)
png(pfp,1080).convert('RGB').save('volleydata_pfp.png');png(light,1000).save('volleydata_mark_on_white.png');png(dark,1000).save('volleydata_mark_on_dark.png');png(badge,400).save('volleydata_badge.png')
S=Image.new('RGB',(1300,560),W)
for n,x,y in((480,30,40),(110,560,40),(44,700,73)):
    b=png(badge,n);S.paste(b,(x,y),b)
b=png(light,320);S.paste(b,(560,190),b);S.paste(I,(930,150,1290,540));b=png(dark,300);S.paste(b,(960,200),b);S.save('final.png')
