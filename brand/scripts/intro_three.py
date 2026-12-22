import sys,json;sys.path.insert(0,'/home/claude/volleydata')
from picks import cards as c, colors, logos, data, model, players
from PIL import Image,ImageDraw
W,H,M=c.W,c.H,c.M;G='#00FF66'
sh,_=players.shares();L={}
for r in data.read_csv(data.D/'boxes.csv'):L.setdefault(r['gid'],{}).setdefault(r['team'],set()).add(players.key(r['player']))
m=model.build(data.all_results(),'2027-01-05',sh,players.rosters(),L);m.start_season(2027)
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

# hook
im,d=page(S)
rows(d,560,['I know who wins','the 2027 NCAA','men\'s volleyball','championship.'],118,'ExtraBold',c.INK,126)
rows(d,1090,['(ok, my algorithm thinks it does)'],46,'Medium',c.MUTE,0)
im.save('/home/claude/s/intro_1_hook.jpg',quality=95,subsampling=0)
# reveal
back={c.name(t):t for t in m.r};top=[back[r['team']] for r in data.read_csv(data.D/'rankings.csv')][:5];print([(t,round(m.r[t])) for t in top])
im,d=page("The algorithm's pick for 2027")
d.text((W/2,300),'Right now it says',font=c.font(46,'Medium'),fill=c.MUTE,anchor='mm')
c._logo(im,top[0],known,(W-300)//2,494,300)
d.text((W/2,730),c.name(top[0]),font=c.font(140,'ExtraBold'),fill=G,anchor='mm')
d.line((W/2-60,836,W/2+60,836),fill='#0BA84A',width=3)
d.text((W/2,896),'Next in line',font=c.font(42,'Medium'),fill=c.MUTE,anchor='mm')
col=(W-2*M)/4
for i,t in enumerate(top[1:]):
    cx=M+col*(i+.5);c._logo(im,t,known,round(cx-58),1000,116)
    d.text((cx,1094),c.name(t),font=c.fit(d,c.name(t),40,col-14,'SemiBold'),fill=c.SOFT,anchor='mm')
d.text((W/2,1186),'This will change as teams play',font=c.font(40,'Medium'),fill=c.MUTE,anchor='mm')
im.save('/home/claude/s/intro_2_pick.jpg',quality=95,subsampling=0)
# algorithm
im,d=page(S)
x=M+36;y=386
def para(lines,size,w,col,gap,after):
    global y
    for t in lines:
        assert d.textlength(t,font=c.font(size,w))<W-2*x,t
        d.text((x,y),t,font=c.font(size,w),fill=col,anchor='lm');y+=gap
    y+=after
para(["So yeah, I built an algorithm","that predicts who wins","every college men's","volleyball game."],74,'Bold',c.INK,84,44)
para(["Every day I'll post the D1 and D2 games and","what % chance each team has to win. Then the","next day you can see how it did."],44,'Medium',c.SOFT,58,34)
para(["I'll also throw in other stats I think are cool."],44,'Medium',c.SOFT,58,34)
para(["It's going to get some wrong. Let's see how many."],44,'Bold',G,58,0)
print('ends',y)
im.save('/home/claude/s/intro_3_algorithm.jpg',quality=95,subsampling=0)

sh_=Image.new('RGB',(1640,675),'gray')
for i,n in enumerate(('1_hook','2_pick','3_algorithm')):sh_.paste(Image.open(f'/home/claude/s/intro_{n}.jpg').resize((540,675)),(i*550,0))
sh_.save('/tmp/sheet.png')
