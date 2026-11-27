from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
FONT = r"C:\Windows\Fonts\msyh.ttc"
BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
PAPER="#f6f3e9"; INK="#263b2d"; MUTED="#7c827b"; BORDER="#d6d6c9"
ACCENT="#4f9264"; SOFT="#e5ede1"; WHITE="#fffef9"; BLUE="#3b6ea5"

def font(size, bold=False): return ImageFont.truetype(BOLD if bold else FONT, size)
def text(d, xy, s, size=14, color=INK, bold=False): d.text(xy, s, font=font(size,bold), fill=color)
def box(d, xy, fill, outline=BORDER, radius=8, width=1): d.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)
def centered(d, xy, s, size=13, color=INK, bold=False):
    x1,y1,x2,y2=xy; f=font(size,bold); bb=d.textbbox((0,0),s,font=f)
    d.text(((x1+x2-(bb[2]-bb[0]))/2,(y1+y2-(bb[3]-bb[1]))/2-bb[1]),s,font=f,fill=color)
def badge(d,x,y,n):
    d.ellipse((x,y,x+22,y+22),fill=BLUE)
    centered(d,(x,y,x+22,y+22),str(n),12,"white",True)
def line(d,xy,fill=BLUE,width=1): d.line(xy,fill=fill,width=width)

def main_mock():
    im=Image.new('RGB',(980,800),'#e7e8e2'); d=ImageDraw.Draw(im)
    wx,wy,ww,wh=50,50,400,700
    box(d,(wx+4,wy+6,wx+ww+4,wy+wh+6),'#d1d2cc',None,14)
    box(d,(wx,wy,wx+ww,wy+wh),PAPER,BORDER,14,2)
    # toolbar
    d.ellipse((wx+16,wy+14,wx+28,wy+26),outline=MUTED,width=2); line(d,[(wx+22,wy+25),(wx+22,wy+33)],MUTED,2)
    x=wx+44
    for label,active,w in [('人物关系',True,74),('线索整理',False,74),('时间线',False,60)]:
        if active: box(d,(x,wy+9,x+w,wy+35),SOFT,'#c9d8c4',7)
        centered(d,(x,wy+9,x+w,wy+35),label,12,ACCENT if active else MUTED,active); x+=w+4
    centered(d,(wx+ww-108,wy+9,wx+ww-78,wy+35),'⋯',20,INK,True)
    line(d,[(wx+ww-68,wy+22),(wx+ww-56,wy+22)],INK,2)
    centered(d,(wx+ww-40,wy+8,wx+ww-10,wy+36),'×',19,INK)
    line(d,[(wx+10,wy+44),(wx+ww-10,wy+44)],BORDER)
    box(d,(wx+10,wy+54,wx+346,wy+86),WHITE,BORDER,7); text(d,(wx+22,wy+62),'搜索 姓名 / 标签 / 关系…',12,'#9aa096')
    box(d,(wx+354,wy+54,wx+386,wy+86),SOFT,'#c3d3be',7); centered(d,(wx+354,wy+54,wx+386,wy+86),'＋',19,ACCENT,True)
    x=wx+10
    for label,w,active in [('全部',54,True),('主角',54,False),('配角',54,False),('有秘密',68,False)]:
        box(d,(x,wy+94,x+w,wy+116),SOFT if active else PAPER,'#c3d3be' if active else BORDER,11)
        centered(d,(x,wy+94,x+w,wy+116),label,11,ACCENT if active else MUTED,active); x+=w+6
    cards=[('张','张三','男 · 医生 · 好人','3 条关系','与李四是父子；欠王五一笔钱'),('李','李四','女 · 律师 · 中立','2 条关系','声称 21:00 独自在书房'),('王','王五','男 · 管家 · 好人','1 条关系','左撇子；地下室钥匙由他保管')]
    cy=wy+128
    for initial,name,tags,rel,note in cards:
        box(d,(wx+10,cy,wx+390,cy+76),WHITE,BORDER,9)
        d.ellipse((wx+24,cy+16,wx+68,cy+60),fill=SOFT,outline='#b9ccb4',width=2); centered(d,(wx+24,cy+16,wx+68,cy+60),initial,16,ACCENT,True)
        text(d,(wx+80,cy+10),name,13,INK,True); text(d,(wx+80,cy+31),tags,11,MUTED); text(d,(wx+80,cy+51),note,10,'#5b6b5e'); text(d,(wx+302,cy+10),rel,10,MUTED); cy+=84
    box(d,(wx+10,cy,wx+390,cy+56),'#fbfaf4','#c9cfc2',9,2); centered(d,(wx+10,cy,wx+390,cy+56),'＋  新增人物',12,ACCENT,True)
    text(d,(wx+12,wy+566),'共 3 人 · 6 条关系 · 已自动保存 21:04',11,MUTED)
    box(d,(wx+232,wy+636,wx+390,wy+666),'#eef3ea','#bcd0b7',15); centered(d,(wx+232,wy+636,wx+390,wy+666),'＋ 快速记一条  Ctrl+N',11,ACCENT,True)
    # annotations
    for n,(bx,by,tx,ty) in enumerate([(460,52,438,63),(460,120,440,130),(460,330,440,340),(460,140,438,152),(460,700,434,706)],1): badge(d,bx,by,n); line(d,[(bx,by+11),(tx,ty)])
    px,py,pw=520,50,440; box(d,(px,py,px+pw,py+700),'#fbfbf7',BORDER,12)
    text(d,(px+20,py+16),'结构说明',16,INK,True); text(d,(px+20,py+45),'低保真：只定布局与信息层级，不定视觉样式',11,MUTED)
    rows=[('顶部栏','左：置顶（灰/绿两态）；中：浏览器式标签页；右：功能菜单、最小化、关闭。\n标签可拖出成独立窗口，也可拖回主窗口。'),('搜索 + 筛选','按姓名、标签、关系类型过滤；窄窗口时筛选可收进下拉。'),('已有内容列表','打开即见已有内容，不先给空白编辑框；当前示例是人物卡片。'),('新增入口跟随标签','当前是人物关系，所以显示「新增人物」；切换标签后自动变化。'),('常驻「快速记一条」','玩的时候高频使用，给快捷键；记完即可回到列表。')]
    y=py+82
    for i,(title,desc) in enumerate(rows,1):
        badge(d,px+20,y+1,i); text(d,(px+50,y),title,13,INK,True)
        for j,ln in enumerate(desc.split('\n')): text(d,(px+50,y+25+j*19),ln,11,'#5b6b5e')
        y+=86
    line(d,[(px+20,py+512),(px+pw-20,py+512)],'#dfe0d2')
    text(d,(px+20,py+526),'要一起定的两件事',13,BLUE,True)
    text(d,(px+20,py+555),'① 默认宽度：320 会挤，380 更稳\n② 钉到桌面的图是静态展示，还是还能继续标注？',11,'#5b6b5e')
    out=OUT/'mockup-main.png'; im.save(out); return out

def capture_mock():
    W,H=1160,640; im=Image.new('RGB',(W,H),'#c4c5bd'); d=ImageDraw.Draw(im)
    def desktop():
        box(d,(24,16,424,H-16),'#fbfbf8','#d9dbd2',6); text(d,(44,30),'剧本 PDF · 第一幕',13,'#6d7268',True)
        for i in range(13):
            width=300-(i%4)*26; box(d,(44,66+i*22,44+width,74+i*22),'#e3e5dd',None,4)
        box(d,(452,16,W-24,H-16),'#e6dfd2','#cfc8b8',6); box(d,(476,40,W-48,240),'#d8cfbe',None,4); centered(d,(476,40,W-48,240),'游戏画面',13,'#9a9484')
        for i in range(6): box(d,(476,264+i*26,896-(i%3)*40,273+i*26),'#d5cebf',None,4)
    desktop(); overlay=Image.new('RGBA',(W,H),(0,0,0,118)); im=Image.alpha_composite(im.convert('RGBA'),overlay); d=ImageDraw.Draw(im)
    # reveal selected screenshot region
    crop=Image.new('RGB',(560,300),'#fbfbf8'); cd=ImageDraw.Draw(crop)
    box(cd,(0,0,360,284),'#fbfbf8','#d9dbd2',6); text(cd,(18,14),'剧本 PDF · 第一幕',13,'#6d7268',True)
    for i in range(10): box(cd,(20,48+i*22,300-(i%4)*20,56+i*22),'#e3e5dd',None,4)
    box(cd,(392,0,560,284),'#e6dfd2','#cfc8b8',5); box(cd,(410,20,550,126),'#d8cfbe',None,4)
    im.alpha_composite(crop.convert('RGBA'),(60,40)); d=ImageDraw.Draw(im)
    d.rectangle((60,40,620,340),outline=ACCENT,width=2)
    for x in (60,340,620):
        for y in (40,190,340): d.rectangle((x-4,y-4,x+4,y+4),fill='white',outline=ACCENT,width=2)
    box(d,(60,14,146,35),'#333333',None,4); text(d,(69,17),'560 × 300',11,'white')
    # toolbar
    box(d,(62,360,1102,416),'#999999',None,10); box(d,(60,356,1100,408),WHITE,'#cfd6c7',10)
    box(d,(72,365,168,399),'#e8f1e4','#a9c8a3',8); centered(d,(72,365,168,399),'转文字 ▾',12,ACCENT,True)
    line(d,[(180,370),(180,395)],'#e2e4da')
    # simple tool glyphs in stable visual groups
    labels=['框','箭头','文字','马赛克','表情','撤销']; x=194
    for label in labels:
        box(d,(x,368,x+34,398),None,None,6); centered(d,(x,368,x+34,398),label,10,'#42544a'); x+=38
    line(d,[(x+4,370),(x+4,395)],'#e2e4da'); x+=18
    for label in ['复制','保存','钉图']:
        centered(d,(x,365,x+50,392),label,11,'#42544a'); x+=55
    text(d,(735,375),'Esc 取消 · Enter 确认',11,'#9aa096')
    centered(d,(1016,365,1047,399),'×',18,'#c0544d'); box(d,(1056,366,1090,399),ACCENT,None,8); centered(d,(1056,366,1090,399),'✓',18,'white',True)
    # pinned image preview
    box(d,(858,60,1126,256),'#aaa',None,10); box(d,(855,56,1123,252),WHITE,'#cfd6c7',10); box(d,(855,56,1123,84),'#eef3ea',None,10)
    text(d,(866,62),'钉住的图 · 拖动 / 缩放',10,'#5b6b5e'); box(d,(864,90,1114,244),'#efece2',None,6)
    d.line([(898,210),(1008,138)],fill='#c0544d',width=3); d.polygon([(1008,138),(990,142),(1003,157)],fill='#c0544d'); text(d,(920,120),'凶手指向…',11,'#c0544d',True)
    badge(d,1108,48,'?')
    # explanations
    for i,(x,title,desc) in enumerate([(40,'左：高频动作','「转文字」放最顺手位置；结果进剪贴板或当前输入框。'),(408,'中：标注工具','框选、箭头、文字、马赛克、表情和撤销，仅作用于选区。'),(776,'右：输出与结束','复制、保存、钉图；取消 / 确认。确认默认执行上次输出。')]):
        box(d,(x,452,x+352,548),'#fbfbf7',BORDER,10); text(d,(x+16,463),title,13,INK,True)
        for j,line_text in enumerate([desc[k:k+31] for k in range(0,len(desc),31)]): text(d,(x+16,489+j*18),line_text,11,'#5b6b5e')
    text(d,(40,568),'选区可重新拖拽、8 向调整；工具条靠近屏幕底部时自动翻到选区上方',11,'#444b45')
    text(d,(40,594),'待定：钉住的图是静态展示，还是双击后还能继续标注？（红色问号处）',11,'#735a2b')
    out=OUT/'mockup-capture.png'; im.convert('RGB').save(out); return out

if __name__=='__main__':
    print(main_mock()); print(capture_mock())
