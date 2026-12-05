"""用验收结果和真实浏览器截图生成第三阶段 Word 报告。"""
import json
from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm,Pt,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

root=Path(__file__).resolve().parents[1]
res=root/'result'
def load(name):return json.loads((res/name).read_text(encoding='utf-8'))
business=load('业务与查询.json')
con={x['case']:x for x in load('双会话并发.json')}
web=load('页面验收.json')
d=Document()
sec=d.sections[0]
sec.page_width=Cm(21);sec.page_height=Cm(29.7)
sec.left_margin=sec.right_margin=Cm(2.2);sec.top_margin=Cm(2.0);sec.bottom_margin=Cm(1.9)
sec.header_distance=Cm(.8);sec.footer_distance=Cm(.85)
def font(style,name,sz,bold=False,color='202A2A'):
    style.font.name=name;style.font.size=Pt(sz);style.font.bold=bold
    style.font.color.rgb=RGBColor.from_string(color)
    f=style.element.get_or_add_rPr().rFonts
    for k in list(f.attrib):
        if 'theme' in k.lower():del f.attrib[k]
    for slot in ('ascii','hAnsi','eastAsia','cs'):f.set(qn('w:'+slot),name)
for name,n,sz,b,c in [('Normal','宋体',11.5,False,'202A2A'),('Title','微软雅黑',23,True,'183F36'),('Heading 1','微软雅黑',19,True,'183F36'),('Heading 2','微软雅黑',13,True,'26594E'),('Caption','微软雅黑',9,False,'455550')]:
    st=d.styles[name];font(st,n,sz,b,c)
    pf=st.paragraph_format;pf.space_before=Pt(6 if name.startswith('Heading') else 0);pf.space_after=Pt(5);pf.line_spacing=1.19
    if name in ('Title','Caption'):st.font.italic=False
    for node in st.element.xpath('./w:pPr/w:pBdr'):node.getparent().remove(node)
sec.header.paragraphs[0].text='数据库系统实验课程　／　校园奶茶店'
footer=sec.footer.paragraphs[0];footer.alignment=WD_ALIGN_PARAGRAPH.RIGHT
footer.add_run('第三阶段实验报告　　');fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');footer._p.append(fld)
d.core_properties.title='校园奶茶店数据库第三阶段实验报告';d.core_properties.author='袁远冬、陆乐天、罗金浩'
def h(t):d.add_heading(t,2)
def p(t):d.add_paragraph(t)
def page(t):d.add_page_break();d.add_heading(t,1)
def caption(t):d.add_paragraph(t,'Caption')
def table(head,rows,width=None):
    t=d.add_table(rows=0,cols=len(head));t.autofit=False
    width=width or [16.6/len(head)]*len(head)
    for col,w in zip(t.columns,width):col.width=Cm(w)
    for i,row in enumerate([head,*rows]):
        cells=t.add_row().cells
        for cell,txt,w in zip(cells,row,width):
            cell.width=Cm(w);pp=cell.paragraphs[0];pp.paragraph_format.space_after=Pt(2);pp.paragraph_format.space_before=Pt(2);pp.paragraph_format.line_spacing=1.12
            run=pp.add_run(str(txt));run.bold=i==0;run.font.size=Pt(10)
            if i==0 or i%2:
                bg=OxmlElement('w:shd');bg.set(qn('w:fill'),'DCEAE4' if i==0 else 'F4F6F4');cell._tc.get_or_add_tcPr().append(bg)
        t.rows[-1]._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
def pic(name,desc,w=16.3):
    pp=d.add_paragraph();pp.alignment=WD_ALIGN_PARAGRAPH.CENTER;pp.paragraph_format.space_after=Pt(1)
    pp.add_run().add_picture(str(res/'截图'/name),width=Cm(w));caption(desc)
def evidence(t):caption('实测记录　'+t)
def vals(case):return next(x for x in business if x['case']==case)
d.add_paragraph('校园奶茶店数据库第三阶段实验报告','Title')
p('数据库编程与事务处理　｜　第 10 至 13 周　｜　v2.0')
p('小组成员　袁远冬、陆乐天、罗金浩　　　　仓库维护　袁远冬')
h('一笔订单从什么时候开始影响库存')
p('顾客在“茶间”保存草稿时仍可改饮品和数量。只有店员确认，系统才确定成交价并扣减可售杯数。供货侧也分两步：管理员登记补货单时库存不动，确认入库后才增加。两个入口都要回答同一个问题：失败时，能否把单据、明细、库存和审计一起恢复？')
table(['业务时点','持久化的数据','库存效果'],[
['草稿 / 待入库','订单头与报价明细；补货单头与各商品计划量','不变'],
['店员确认订单','明细保存报价、减免比例、成交价；单头保存实收及状态','逐商品扣减、逐项审计'],
['管理员确认入库','补货单保留明细，填写经办人及入库时间','逐商品增加、逐项审计']], [3.4,8.2,5])
h('实验基线与复现条件')
p('从前两阶段版本重建独立数据库，沿用六款固定菜单、四名会员、三名员工和七张历史订单。基线中六张订单已完成，另一张已取消。迁移按旧明细计算历史实收，保留成交价；历史折扣字段留空。')
p('使用 SQL Server 2025 Express 17.0.1000.7、ODBC Driver 18 和 Windows 身份验证。并发实验把 D001 珍珠奶茶记为 P、D002 满杯百香果记为 Q，每轮独立初始化为 10、8 杯。')
h('验收结果')
p(f'共核对 {len(business)} 项数据库业务与查询、{len(con)} 组双会话实验。实际浏览器分别以管理员、会员、店员登录，验证盘点、补货、保存草稿和确认成交。两单各买 6 杯，第二单因余量 4 杯保留草稿。')
evidence('业务与查询.json、双会话并发.json、页面验收.json、死锁图.xdl。')
page('第 10 周　封装销售、补货与折扣规则')
h('按营业日期核对销售')
p('usp_SalesStats 接受 UTC 起止日期，包含两端当天。总订单数取自已完成单头，避免同一订单买两种茶时重复计数。商品小计来自内联表值函数 fn_SalesSummary，可以继续用 SELECT 过滤或排序。')
pic('01-销售查询.png','图 1　管理员输入 10 月 1 日至 4 日并查询。页面显示 6 单、15 杯、86 元；表中各商品实收之和与总额相同。')
h('异常、空集与价格快照')
table(['调用或输入','数据库实测结果'],[
['销售区间无成交 / 起止颠倒','合法空区间返回 0 单、0 杯、0 元和空明细；日期颠倒或空参数由过程返回 51302。'],
['fn_RestockQty(P, NULL / 8 / 13)','当前 10 杯，阈值 10。默认建议补 10 杯到 20；显式目标 8 和 13 分别返回 0、3。错号及负目标返回 NULL。'],
['会员、散客、满额','未满 50 元时会员减 5%，散客原价；满 50 元减 10%。按单计算比例，逐杯四舍五入，再乘数量。'],
['fn_DealPrice(6, 1.2)','非法减免比例返回 NULL。完成规则也会拒绝绕过过程写入的错误折扣。']], [5.6,11])
p('过程适合执行业务动作或返回多个结果集，函数适合嵌入查询或表达式。成交价和实际比例在确认时写入明细，此后改菜单价不会改动已经保存的价格。')
evidence('function.sql、procedure.sql；业务与查询.json 中的销售、缺口、折扣和错参用例。')
page('第 11 周　从触发器审计到窗口分析')
h('一条语句更新两款饮品')
p('在 10、8 杯的基线上同时加 2。tr_InventoryAudit 按 ProductCode 连接 inserted 和 deleted，为每种饮品保留旧值、新值、差额、操作类型、人员和 UTC 时间。插入没有旧值，删除没有新值。')
table(['操作','审计旧值 → 新值','核对结果'],[
['批量 UPDATE','P 10 → 12；Q 8 → 10','同一语句产生两条，各增 2 杯'],
['单商品盘点（页面）','P 10 → 11','经办 E003，原因为“门店盘点”'],
['登记再删除零库存行','NULL → 0；0 → NULL','保留 INSERT 和 DELETE 两种事件']],[5.1,5.0,6.5])
h('三种窗口回答三个不同的问题')
p('先按商品聚合销量，再用 DENSE_RANK 排名。累计值先按营业日合并，按日期从第一天累加。移动平均保留每张订单，按下单时间与单号稳定排序，取当前及前两张已完成订单。')
table(['项目','按查询顺序的实测结果','业务含义'],[
['销量名次','D003 5 杯第 1；D001 4 杯第 2；D002、D004 各 3 杯并列第 3','同量同名次'],
['逐日累计（元）','31.00 → 35.00 → 55.00 → 86.00','末日与总实收相同'],
['近三笔均值（元）','19.00、15.50、11.67、12.00、15.00、17.00','末笔取 (20+21+10)/3']],[3.3,8.6,4.7])
h('订单完成触发器')
p('tr_OrderComplete 对整批单头检查原状态、明细、商品、折扣与实收，并按商品汇总同单需求。实测一条状态更新同时完成 P×2 和 Q×1，两单完成后库存为 8、7。把两张草稿直接改为完成而不提供合法结算数据，数据库撤回整条语句。')
evidence('trigger.sql、window_query.sql；业务与查询.json 保存三个窗口的完整输出和批量触发结果。')
page('第 12 周　分类路径与订单完成事务')
h('从指定节点向下递归')
p('分类表以 ParentId 引用本表主键。锚点选定起点，递归项连接“子节点的 ParentId = 上一步 CategoryId”。路径同时保留中文名称和已访问编号，避免沿同一编号无限递归，递归上限为 64。结果含起点本身，深度 0。')
table(['起点','节点序列（按深度、编号）','解释'],[
['1 饮品','1、2、3、4、5、6、7','三层；分为调制饮品和清饮'],
['2 调制饮品','2、4、5','下一层为奶茶和果茶'],
['4 奶茶 / 99 不存在','仅 4 / 零行','区分叶节点与缺失起点']],[3.6,6.5,6.5])
h('一张订单的原子边界')
p('usp_CompleteOrder 先锁住单头，只接受草稿，再锁定明细、计算折扣、保存实收。状态更新引发扣库触发器。三行会员订单含 P×2、P×1、Q×2，合并后需 P×3、Q×2。32 元报价减 5%，实收 30.40 元，库存 10/8 变为 7/6，产生两条审计。')
p('另一次保留 P×2 并把 Q 改为 9 杯。按编号先扣 P，随后 Q 的库存条件不成立，报 51306。事务结束后 P/Q 仍为 10/8，单头仍是草稿，折扣和成交价写入均撤回，新增审计为零。重复确认已完成单报 51307。')
pic('05-成交折扣.png','图 2　另一次浏览器验证。会员先保存两杯珍珠奶茶的草稿，店员确认后点“查看”。两杯各减 0.30 元，明细显示合计 11.40 元。')
evidence('recursive_query.sql、order_transaction.sql；业务与查询.json 中“已扣 P 后 Q 缺货”保存六组业务表前后快照。')
page('第 12 周　从待入库单到库存增加')
p('补货单头用 ReceiptNo 标识一次来货，明细以“单号、商品”作联合主键。各行数量必须为正整数。登记与确认分属两个动作，这使待入库单能够保留人工计划，也为后续替换为预测补货量留下入口。')
pic('03-待入库.png','图 3　管理员登记 S3-WEB，商品 D001、数量 5。单据显示“待入库”，此时盘点后的库存仍为 11。')
pic('04-已入库.png','图 4　点击该行“确认入库”后，S3-WEB 变为“已入库”。数据库独立查询得到 16 杯，其余两张单据仍待入库。')
h('中途异常如何验证')
p('SQL 正例同时为 P 加 5、Q 加 3，结果为 15/11，单头含入库时间，两条审计与两行来货一一对应。对同一单据再次入库报 51311。另一轮在测试副本临时安装故障触发器：库存已经写入、单头更新但尚未提交时抛出 51390。')
table(['核对项','故障前','回滚后'],[['可售库存 P / Q','10 / 8','10 / 8'],['S3-P 状态 / 入库时间','PENDING / NULL','PENDING / NULL'],['计划量 / 新增审计','P×5 / 0 条','P×5 / 0 条']], [6,5.3,5.3])
evidence('restock_transaction.sql；业务与查询.json 与页面验收.json。故障触发器由测试脚本创建并在该用例结束时移除。')
page('第 13 周　同一杯库存上的等待与读取')
c=con['write_commit'];obs=next(x for x in c['trace'] if x['event']=='lock snapshot')
sa=c['sessions']['A']['SPID'];sb=c['sessions']['B']['SPID']
key=obs['inventory_keys'][0]['KeyResource'];req=obs['requests'][0]
p(f'A、B 使用独立连接，实测会话编号为 {sa}、{sb}。A 在外层事务内完成 P×2 并暂停；B 尝试入库 P×5。观察连接查询 DMV，将 Inventory 主键资源 {key} 映射回 D001。')
table(['观察时点','授予或等待','结果'],[
['A1 已执行','A 持有 KEY / X / GRANT','订单和 P 的扣减尚未最终提交'],
['B1 已发起',f'B 请求 KEY / U / WAIT，{req["wait_type"]}','blocking_session_id 指向 A'],
['A2 提交','B 得锁并提交','P = 10 − 2 + 5 = 13；单据均完成'],
['重置，A2 改回滚','B 得锁并提交','P = 10 + 5 = 15；订单保留草稿']],[3.4,6.2,7])
h('相同初值下比较隔离级别')
table(['会话设置','执行次序与实际读值'],[
['READ UNCOMMITTED','A 暂加 5；B 读 15；A 回滚后 B 再读 10，第一次读到了从未提交的补货。'],
['READ COMMITTED（读写）','本库 RCSI 关闭。A 暂加 5；B 读取时等待，A 回滚后返回 10。'],
['READ COMMITTED（两次读）','A 读 10；B 入库并提交；同一事务内 A 第二次读 15。'],
['REPEATABLE READ','A 首读 10 并保持事务；B 入库等待；A 再读仍为 10。A 提交后 B 才把库存改成 15。']],[5.7,10.9])
p('普通等待只有一个方向，持锁方提交或回滚即可放行。可重复读保护已经读取的库存键。这里检验的是同一商品的两次读取，实验未覆盖范围插入导致的幻读。各轮 A、B 在末尾检查 @@TRANCOUNT，均为 0。')
evidence('双会话并发.json 保存每一步 UTC 时间、@@SPID、读值、锁模式及授予状态；observe.sql 可现场查看。')
page('第 13 周　死锁、同序改进与防超卖')
c=con['deadlock'];a=c['sessions']['A']['SPID'];b=c['sessions']['B']['SPID']
p('同一外层订单事务依次完成 P×2、Q×1；补货事务反向尝试 Q+3、P+5。两个独立单据使每一笔写入都经过真实业务过程，并可在第一笔后停住观察。')
h('反向访问形成环')
table(['步骤','订单会话 A','补货会话 B'],[
['A1、B1','持有 P 的排他键锁','持有 Q 的排他键锁'],
['A2','请求 Q 的更新锁，等待 B','仍持有 Q'],
['B2','持有 P，等待 B 释放 Q','请求 P，等待 A 释放 P'],
['引擎处理','获得 Q，两笔提交','低优先级成为 1205 牺牲者，整笔回滚']],[2.6,7,7])
p(f'等待图：A（{a}）→ Q → B（{b}）→ P → A（{a}）。箭头从会话指向所请求的键，再指向持有者。system_health 原生 XDL 中有两个 PK_Inventory 的 keylock，owner 均为 X，waiter 均请求 U。订单提交后 P/Q 为 8/7，B 的两张补货单均保留待入库。')
pp=d.add_paragraph();pp.alignment=WD_ALIGN_PARAGRAPH.CENTER;pp.add_run().add_picture(str(res/'等待关系.png'),width=Cm(14.6))
caption('图 5　由本次死锁事件绘制的等待环。A、B 在同一个库存主键索引上分别持有一把锁，各自请求对方所持的键。')
h('同一组业务重跑')
p('把补货顺序也改为 P 后 Q。B 在第一步等待 P，此时尚未占住 Q，A 可继续完成并提交。随后 B 入库，最终 P=10−2+5=13、Q=8−1+3=10。该次仍记录到普通等待，反向依赖环已经消失。过程内部对多商品也按编号逐项访问。')
h('两张订单竞争最后 10 杯')
p('两张草稿各买 P×6。A 确认后保留事务，B 的条件更新等待。A 提交后 B 在余量 4 上重新判断，报 51306。最终只有 S3-SIX-A 完成，S3-SIX-B 为草稿，库存 4。失败订单没有成交快照和库存审计。')
evidence('deadlock、ordered、oversell 各有 A/B 两份脚本。死锁图.xdl 可用 SSMS 查看本次 victim、owner 和 waiter。')
page('实验总结与小组分工')
h('为何同时核对单据、库存和审计')
p('一次报错只能说明某条语句没有成功。以补货为例，界面返回失败时，如果库存已经增加而单据仍待入库，下一次点击就会重复增加。此次验证在同一用例内保存单头、明细、库存和审计的前后值，区分了入口拒绝与写入后的整体回滚。')
p('同步更新同款饮品时，用已提交的库存值检验更新条件，可以避免两个会话都按原有 10 杯放行。多商品场景还有访问顺序的问题：两个事务即使分别满足数量约束，仍可能彼此等待；这就是需要在真实双连接里验证顺序的原因。')
h('责任与课堂演示')
table(['成员','本阶段负责范围','可复核的演示'],[
['袁远冬','关系扩展、订单边界、版本整合及仓库维护','展示单次扣库、订单回滚、争购与从基线启动。'],
['陆乐天','库存调整、补货函数、审计及入库事务','展示批量审计、重复入库、故障后六组数据对照。'],
['罗金浩','销售与层级查询、角色页面、并发证据及报告','讲解窗口指标、页面截图和 A/B 死锁图。']],[2.4,7.1,7.1])
h('材料索引')
p('第 10 至 13 周的逐项依据分别为《第10周任务讲解》《第11周任务讲解》《第十二周任务讲解》《第十三周任务讲解》。提交目录中的 README 说明运行环境和复现次序；“代码”含完整应用及 SQL，“结果”含逐项实际数据与截图，ai_log 记录 AI 辅助和人工确认范围。')
evidence('当前文档中的图 1 至图 4 取自本轮浏览器验收，图 5 对应实测死锁；锁分析与业务核对表分别取自两份 SQL Server 实测 JSON。')
out=root/'report';out.mkdir(exist_ok=True)
d.save(out/'校园奶茶店数据库第三阶段实验报告.docx')
