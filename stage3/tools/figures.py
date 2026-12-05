"""从实测会话记录绘制等待环；图上会话编号来自本轮结果。"""
import json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont

root=Path(__file__).resolve().parents[1]/'result'
record=next(x for x in json.loads((root/'双会话并发.json').read_text(encoding='utf-8')) if x['case']=='deadlock')
a,b=(record['sessions'][s]['SPID'] for s in 'AB')
im=Image.new('RGB',(1170,224),'white');g=ImageDraw.Draw(im)
font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',27)
small=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',23)
for xy,title,detail in [((10,52,320,176),f'订单会话 A　{a}','持有 P 的 X 键锁'),((845,52,1155,176),f'补货会话 B　{b}','持有 Q 的 X 键锁')]:
    g.rounded_rectangle(xy,radius=14,fill='#e4eee9',outline='#426a5a',width=2)
    x=(xy[0]+xy[2])//2;g.text((x,89),title,font=font,fill='#203d34',anchor='mm');g.text((x,135),detail,font=small,fill='#344b41',anchor='mm')
g.line((325,78,839,78),fill='#355f50',width=4);g.polygon([(839,78),(820,68),(820,88)],fill='#355f50')
g.line((325,154,839,154),fill='#965840',width=4);g.polygon([(325,154),(344,144),(344,164)],fill='#965840')
g.text((582,49),'A 请求 Q 的 U 锁，等待 B',font=small,fill='#355f50',anchor='mm')
g.text((582,183),'B 请求 P 的 U 锁，等待 A',font=small,fill='#87432d',anchor='mm')
im.save(root/'等待关系.png')
