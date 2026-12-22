from hacker import *
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
F=TTFont('/home/claude/volleydata/fonts/BarlowCondensed-ExtraBold.ttf');gs=F.getGlyphSet();cm=F.getBestCmap();CAP=F['OS/2'].sCapHeight
def text(t,x,base,h,col,track=0):
    k=h/CAP;s=''
    for c in t:
        g=cm[ord(c)];p=SVGPathPen(gs);gs[g].draw(p)
        s+=f'<path transform="translate({x:.1f} {base}) scale({k:.4f} {-k:.4f})" d="{p.getCommands()}" fill="{col}"/>';x+=gs[g].width*k+track
    return s,x-track
def vee(x,base,h,w,left,right,uid,sw):
    m=x+w/2;t=base-h+sw/2;b=base-sw*.62;gap=h*.018
    d=f'M{x+sw/2} {t} L{m} {b} L{x+w-sw/2} {t}'
    return (f'<clipPath id="wl{uid}"><rect x="{x-50}" y="0" width="{m-gap-x+50}" height="2000"/></clipPath><clipPath id="wr{uid}"><rect x="{m+gap}" y="0" width="{w}" height="2000"/></clipPath>'
     f'<g fill="none" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"><path clip-path="url(#wl{uid})" d="{d}" stroke="{left}"/><path clip-path="url(#wr{uid})" d="{d}" stroke="{right}"/></g>')
def wide(main,acc,line,uid,bg=None,rows=7,seam=11):
    H=300;b=400;s=vee(60,b,H,270,main,acc,uid,76)
    r=158;cx=60+270+r+8;s+=dball(cx,b-H/2,r,uid,rows,seam,line)
    a,x=text('LLEY',cx+r+18,b,H,main,8);c,x=text('DATA',x+14,b,H,acc,8)
    W_=x+60
    return svg((f'<rect width="{W_}" height="500" fill="{bg}"/>' if bg else '')+s+a+c,f'0 0 {W_:.0f} 500'),W_
def stacked(uid):
    a,x=text('VOLLEY',0,0,1,'#FFFFFF');
    h=98;_,w1=text('VOLLEY',0,0,h,'#fff',4);_,w2=text('DATA',0,0,h,'#fff',4);x0=500-(w1+w2+4)/2
    a,x=text('VOLLEY',x0,738,h,'#FFFFFF',4);c,_=text('DATA',x+4,738,h,G,4)
    return svg(f'<rect width="1000" height="1000" fill="{K}"/><g transform="translate(0 68)"><g transform="translate(500 364) scale(.60) translate(-500 -478)">{hmark("#FFFFFF",G,K,uid,7,15)}</g>{a}{c}</g>')
dk,wd=wide('#FFFFFF',G,K,'w1');dkbg,_=wide('#FFFFFF',G,K,'w3',K);lt,_=wide('#0A0F0D','#00C853',K,'w2');st=stacked('s1');post,_=wide('#0A0F0D','#00C853',K,'w4',None,5,15)
if __name__=='__main__':
    for n,s,w in(('volleydata_wordmark_dark',dkbg,2000),('volleydata_wordmark_on_dark',dk,2000),('volleydata_wordmark_on_white',lt,2000),('volleydata_stacked',st,1080),('volleydata_post',post,1400)):
        open(n+'.svg','w').write(s);im=png(s,w);(im.convert('RGB') if n in('volleydata_stacked','volleydata_wordmark_dark') else im).save(n+'.png')
    S=Image.new('RGB',(1500,1010),'white')
    b=png(dkbg,960);S.paste(b,(20,20),b);b=png(lt,960);S.paste(b,(20,360),b);b=png(lt,300);S.paste(b,(40,740),b)
    b=png(st,470);S.paste(b,(1010,20),b)
    for n,x in((150,1010),(110,1200),(60,1350)):
        b=png(st,n*3).resize((n,n),Image.LANCZOS);m=Image.new('L',(n*4,n*4),0);ImageDraw.Draw(m).ellipse((0,0,n*4,n*4),fill=255);S.paste(b,(x,560),m.resize((n,n)))
    S.save('words.png');print(wd)
