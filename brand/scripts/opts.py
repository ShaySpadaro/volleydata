import cairosvg,io,math
from PIL import Image,ImageDraw
Y,I,W='#FFC72C','#111827','#FFFFFF'
def ball(cx,cy,r,fill,line,sw):
    # volleyball: three seams swirling from the centre, each with one parallel panel line
    s=f'<g transform="translate({cx} {cy}) scale({r/100})"><clipPath id="c{int(cx)}{int(r)}"><circle r="100"/></clipPath><circle r="100" fill="{fill}"/><g clip-path="url(#c{int(cx)}{int(r)})" fill="none" stroke="{line}" stroke-width="{sw*100/r}" stroke-linecap="round">'
    for a in(0,120,240):
        s+=f'<g transform="rotate({a})"><path d="M0 0 C 10 -45 45 -78 95 -82"/><path d="M 29 -47 C 52 -30 78 -26 115 -34"/></g>'
    return s+'</g></g>'
A=f'<rect width="1000" height="1000" fill="{Y}"/><clipPath id="k"><circle cx="500" cy="500" r="330"/></clipPath><circle cx="500" cy="500" r="330" fill="{I}"/><g clip-path="url(#k)"><g transform="rotate(-32 500 500)" stroke-linecap="round" stroke-width="104" fill="none"><path d="M100 360H470" stroke="{W}"/><path d="M100 500H700" stroke="{Y}"/><path d="M100 640H560" stroke="{W}"/></g></g>'
B=f'<rect width="1000" height="1000" fill="{I}"/><g fill="none" stroke-width="128" stroke-linecap="round"><path d="M250 390 L476 740" stroke="{W}"/><path d="M750 390 L524 740" stroke="{Y}"/></g><path d="M500 560V900" stroke="{I}" stroke-width="16"/>'+ball(500,316,132,W,I,13)
B=f'<rect width="1000" height="1000" fill="{I}"/><g fill="none" stroke-width="132" stroke-linecap="round" stroke-linejoin="round"><clipPath id="l"><rect x="0" y="0" width="491" height="1000"/></clipPath><clipPath id="r"><rect x="509" y="0" width="491" height="1000"/></clipPath><path clip-path="url(#l)" d="M248 400 L500 762 L752 400" stroke="{W}"/><path clip-path="url(#r)" d="M248 400 L500 762 L752 400" stroke="{Y}"/></g>'+ball(500,348,138,W,I,13)
C=f'<rect width="1000" height="1000" fill="{W}"/>'+ball(500,410,250,Y,I,20)+f'<clipPath id="p"><rect x="190" y="730" width="620" height="104" rx="52"/></clipPath><g clip-path="url(#p)"><rect x="190" y="730" width="400" height="104" fill="{I}"/><rect x="606" y="730" width="220" height="104" fill="{Y}"/></g>'
O={'A':A,'B':B,'C':C}
def png(b,n):
    s=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 1000">{b}</svg>'
    return Image.open(io.BytesIO(cairosvg.svg2png(bytestring=s.encode(),output_width=n))).convert('RGB')
if __name__=='__main__':
    S=Image.new('RGB',(1500,720),'#FFFFFF')
    for i,(k,b) in enumerate(O.items()):
        for n,x,y in((420,40,30),(110,60,520),(44,230,553)):
            im=png(b,n);m=Image.new('L',(n*4,n*4),0);ImageDraw.Draw(m).ellipse((0,0,n*4-1,n*4-1),fill=255)
            S.paste('#CBD5E1',(i*500+x-2,y-2,i*500+x+n+2,y+n+2)) if 0 else None
            S.paste(im,(i*500+x,y),m.resize((n,n),Image.LANCZOS))
    S.save('opts.png')
