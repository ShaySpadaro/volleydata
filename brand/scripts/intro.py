import sys,json;sys.path.insert(0,'/home/claude/volleydata')
from picks import cards as c, colors, logos, data, model, players
from PIL import Image,ImageDraw
W,H,M=c.W,c.H,c.M;G='#00FF66'
sh,_=players.shares();m=model.build(data.all_results(),'2027-01-05',sh,players.rosters());m.start_season(2027)
p=m.predict('Penn St.','Ball St.');print('PSU',p)
known,pal=logos.slugs(),colors.table()
def page(sub):
    im=Image.open(c.ROOT/'brand/background.png').convert('RGB');d=ImageDraw.Draw(im)
    k=Image.open(c.ROOT/'brand/volleydata_post.png').convert('RGBA');k=k.resize((600,round(k.height*600/k.width)),Image.LANCZOS)
    im.paste(k,((W-600)//2,round(112-k.height/2)),k)
    d.text((W/2,184),sub,font=c.font(44,'SemiBold'),fill=c.INK,anchor='mm')
    line(d,c.TOP);line(d,c.BOTTOM);d.text((W/2,1274),'@volleydata',font=c.font(36,'SemiBold'),fill=c.MUTE,anchor='mm')
    return im,d
def line(d,y):d.line((M,y,W-M,y),fill=c.LINE,width=3)
def rows(d,y,texts,size,w,col,gap):
    for i,t in enumerate(texts):d.text((W/2,y+i*gap),t,font=c.fit(d,t,size,W-2*M,w),fill=col,anchor='mm')
S="Men's college volleyball, by the numbers"
# 1
im,d=page(S)
rows(d,350,['Who wins tonight?'],150,'ExtraBold',c.INK,0)
rows(d,478,["Win chances for every D1 and D2","men's match, every day of the season"],56,'SemiBold',c.SOFT,64)
line(d,640)
g=dict(home='Penn St.',away='Ball St.',p_home=p,neutral=0,time='January 8')
d.text((W/2,700),'Early look: January 8, at Penn State',font=c.font(42,'Medium'),fill=c.MUTE,anchor='mm')
room=W/2-M-160-40
for t,l in(('Ball St.',True),('Penn St.',False)):
    c._logo(im,t,known,M if l else W-M-160,850,160)
    f=(p<.5)==l
    d.text((M+190 if l else W-M-190,850),{'Ball St.':'Ball State','Penn St.':'Penn State'}[t],font=c.font(66,'Bold'),fill=c.INK if f else c.MUTE,anchor='lm' if l else 'rm')
a,b=colors.pair('Ball St.','Penn St.',pal,known);c._bar(im,1-p,a,b,970,96)
d.text((W/2,1140),'This changes with every result once the season starts',font=c.font(40,'Medium'),fill=c.MUTE,anchor='mm')
im.save('/home/claude/s/intro_1.jpg',quality=95,subsampling=0)
# 2
im,d=page("What I'll be posting")
h=(c.BOTTOM-c.TOP)/3
for i,(t,ls) in enumerate((('Predictions',["Every match day: each team's","chance to win, before they play"]),
    ('Results',['The next day: final scores, plus who led in','kills, assists, digs, blocks and aces']),
    ('Interesting data',['All season: other numbers that catch my eye,','like if tough serving is worth the errors']))):
    y=c.TOP+i*h
    if i:line(d,y)
    d.text((W/2,y+98),t,font=c.font(100,'ExtraBold'),fill=G if i==2 else c.INK,anchor='mm') if 0 else d.text((W/2,y+98),t,font=c.font(100,'ExtraBold'),fill=c.INK,anchor='mm')
    rows(d,y+204,ls,50,'SemiBold',c.SOFT,60)
im.save('/home/claude/s/intro_2.jpg',quality=95,subsampling=0)
# 3
im,d=page('How good is it?')
d.text((W/2,440),'80%',font=c.font(330,'ExtraBold'),fill=G,anchor='mm')
rows(d,640,['802 of 1,002 matches picked right','when I tested it on the 2026 season'],60,'Bold',c.INK,70)
c._bar.__globals__['pct']=lambda v:''
c._bar(im,.80,G,'#22312A',800,72)
line(d,940)
rows(d,1016,['That means about 1 in 5 will be wrong.',"I'll post those too."],54,'SemiBold',c.SOFT,64)
rows(d,1178,['See you in January'],64,'ExtraBold',c.INK,0)
im.save('/home/claude/s/intro_3.jpg',quality=95,subsampling=0)
s=Image.new('RGB',(1640,675),'gray')
for i in(1,2,3):s.paste(Image.open(f'/home/claude/s/intro_{i}.jpg').resize((540,675)),((i-1)*550,0))
s.save('/tmp/sheet.png')
