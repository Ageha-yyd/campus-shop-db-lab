"""在独立 _Test 数据库逐项比较预期与实测。"""
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from decimal import Decimal
import pyodbc
from stage3.tools.install import connection, SQL, STAGE
from stage2.tools.setup import execute_script

def query(db, sql, *params):
    cur=db.execute(sql,*params)
    sets=[]
    while True:
        if cur.description:
            keys=[d[0] for d in cur.description]
            sets.append([dict(zip(keys,r)) for r in cur.fetchall()])
        if not cur.nextset(): break
    return sets

def dump(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2,default=str),encoding='utf-8')

def snapshot(db):
    return {key:query(db,sql)[0] for key,sql in {
        'inventory':"SELECT ProductCode,Quantity FROM dbo.Inventory WHERE ProductCode IN ('D001','D002') ORDER BY ProductCode",
        'orders':"SELECT OrderNo,Status,PaidAmount,StockApplied FROM dbo.ShopOrder WHERE OrderNo LIKE 'S3-%' ORDER BY OrderNo",
        'lines':"SELECT OrderNo,LineNumber,ProductCode,Quantity,ListPrice,DiscountRate,UnitPrice FROM dbo.OrderLine WHERE OrderNo LIKE 'S3-%' ORDER BY OrderNo,LineNumber",
        'receipts':"SELECT ReceiptNo,Status,ReceivedAt,EmployeeCode FROM dbo.Restock WHERE ReceiptNo LIKE 'S3-%' ORDER BY ReceiptNo",
        'receipt_lines':"SELECT ReceiptNo,ProductCode,Quantity FROM dbo.RestockLine WHERE ReceiptNo LIKE 'S3-%' ORDER BY ReceiptNo,ProductCode",
        'audit':"SELECT ProductCode,BeforeQty,AfterQty,Delta,EventType,Actor,Reason,RecordedAt FROM dbo.StockAudit WHERE ProductCode IN ('D001','D002') OR ProductCode LIKE 'S3-%' ORDER BY AuditId",
    }.items()}

def options():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--server',default=r'.\SQLEXPRESS')
    p.add_argument('--database',required=True)
    p.add_argument('--out',type=Path,default=STAGE/'result')
    a=p.parse_args()
    if not (a.database.startswith('MilkTeaShopV20') and a.database.endswith('_Test')):
        p.error('需要独立的 MilkTeaShopV20…_Test 库')
    return a

def run(a):
    db=connection(a.server,a.database)
    events=[]
    def check(label,sql,expected,evaluate=lambda x:x):
        rows=query(db,sql)
        actual=evaluate(rows)
        events.append(dict(case=label,sql=sql,expected=expected,actual=actual,rows=rows))
        assert actual==expected,(label,expected,actual)
    def reject(label,sql,code):
        before=snapshot(db)
        try: query(db,sql)
        except pyodbc.Error as e:
            msg=str(e)
            assert str(code) in msg,(label,msg)
        else: raise AssertionError(label+' 应失败')
        after=snapshot(db)
        assert before==after and db.execute('SELECT @@TRANCOUNT').fetchval()==0,label
        events.append(dict(case=label,sql=sql,expected=f'错误 {code}，全部业务表保持初值',actual=msg,before=before,after=after,open_transactions=0))
    def reset(): execute_script(db,SQL/'concurrency/init.sql')
    def success(label,sql,expected,extract):
        before=snapshot(db)
        rows=query(db,sql)
        after=snapshot(db)
        actual=extract(after)
        assert actual==expected,(label,actual,expected)
        events.append(dict(case=label,sql=sql,expected=expected,actual=actual,before=before,after=after,rows=rows))
    def stocks(s):return [v['Quantity'] for v in s['inventory']]
    def state(s,no):return next(r for r in s['orders'] if r['OrderNo']==no)
    scalar=lambda x:next(iter(x[0][0].values()))
    try:
        reset()
        check('销售日期首尾均包含',"EXEC dbo.usp_SalesStats '20261001','20261004'",[6,15,Decimal('86.00')],lambda x:list(x[0][0].values()))
        check('无销售日期',"EXEC dbo.usp_SalesStats '20000101','20000101'",[0,0,0,[]],lambda x:[*x[0][0].values(),x[1]])
        reject('起止颠倒',"EXEC dbo.usp_SalesStats '20261004','20261001'",51302)
        reject('空日期',"EXEC dbo.usp_SalesStats NULL,'20261001'",51302)
        check('表值函数可组合',"SELECT * FROM dbo.fn_SalesSummary('20261001','20261004') ORDER BY ProductCode",[('D001',4,3),('D002',3,2),('D003',5,3),('D004',3,2)],lambda x:[(r['ProductCode'],r['UnitsSold'],r['OrderCount']) for r in x[0]])
        check('无效日期表值函数返回空集',"SELECT * FROM dbo.fn_SalesSummary('20261201',NULL)",[],lambda x:x[0])
        check('补货触线、达标、指定目标及无效商品',"SELECT dbo.fn_RestockQty('D001',NULL) AtLow,dbo.fn_RestockQty('D001',8) AtTarget,dbo.fn_RestockQty('D001',13) Missing,dbo.fn_RestockQty('X',NULL) Bad,dbo.fn_RestockQty('D001',-1) InvalidTarget",[10,0,3,None,None],lambda x:list(x[0][0].values()))
        check('会员、散客、满额及非法折扣',"SELECT dbo.fn_DiscountRate(1,12) MemberRate,dbo.fn_DiscountRate(0,12) GuestRate,dbo.fn_DiscountRate(1,50) LargeRate,dbo.fn_DiscountRate(NULL,10) Invalid,dbo.fn_DealPrice(6,1.2) BadPrice,dbo.fn_DiscountRate(0,-1) Negative",[Decimal('.05'),0,Decimal('.10'),None,None,None],lambda x:list(x[0][0].values()))
        success('库存调整并记录原因',"EXEC dbo.usp_AdjustStock 'D001',2,N'午间盘点','E003'",[12,2,'E003','午间盘点'],lambda s:[stocks(s)[0],*[s['audit'][-1][k] for k in ('Delta','Actor','Reason')]])
        for label,params,code in [('调整量为零',"'D001',0,N'复盘','E003'",51303),('空调整量',"'D001',NULL,N'复盘','E003'",51303),('原因空白',"'D001',1,N'  ','E003'",51303),('商品无效',"'X',1,N'复盘','E003'",51305),('员工无效',"'D001',1,N'复盘','X'",51304),('调整后库存为负',"'D001',-30,N'复盘','E003'",51306)]:
            reject(label,'EXEC dbo.usp_AdjustStock '+params,code)
        reset()
        check('批量审计覆盖两行',"UPDATE dbo.Inventory SET Quantity=Quantity+2 WHERE ProductCode IN ('D001','D002'); SELECT ProductCode,BeforeQty,AfterQty FROM dbo.StockAudit ORDER BY ProductCode",[['D001',10,12],['D002',8,10]],lambda x:[list(r.values()) for r in x[0]])
        check('单行新增与删除库存时保留缺失侧',"BEGIN TRAN; INSERT dbo.Product(ProductCode,ProductName,Category,UnitPrice) VALUES('S3-T',N'临时茶',N'纯茶',4); INSERT dbo.Inventory(ProductCode,Quantity) VALUES('S3-T',0); DELETE dbo.Inventory WHERE ProductCode='S3-T'; SELECT EventType,BeforeQty,AfterQty FROM dbo.StockAudit WHERE ProductCode='S3-T' ORDER BY AuditId; ROLLBACK",[['INSERT',None,0],['DELETE',0,None]],lambda x:[list(r.values()) for r in x[0]])
        reset()
        reject('未核对金额直接完成',"UPDATE dbo.ShopOrder SET Status='COMPLETED',StockApplied=1,EmployeeCode='E001',PaidAmount=99 WHERE OrderNo='S3-ORDER'",51308)
        reject('多行状态语句整体拒绝',"UPDATE dbo.ShopOrder SET Status='COMPLETED' WHERE OrderNo IN ('S3-ORDER','S3-Q')",51307)
        complete="EXEC dbo.usp_CompleteOrder 'S3-ORDER','E001'"
        query(db,"UPDATE dbo.ShopOrder SET MemberCode='M001' WHERE OrderNo='S3-ORDER'; INSERT dbo.OrderLine(OrderNo,LineNumber,ProductCode,Quantity,UnitPrice) VALUES ('S3-ORDER',2,'D001',1,6),('S3-ORDER',3,'D002',2,7)")
        success('会员多行多品完成，逐杯四舍五入',complete,[[7,6],'COMPLETED',Decimal('30.40'),2],lambda s:[stocks(s),state(s,'S3-ORDER')['Status'],state(s,'S3-ORDER')['PaidAmount'],len(s['audit'])])
        reject('订单重复完成',complete,51307)
        reject('直接修改完成状态为草稿', "UPDATE dbo.ShopOrder SET Status='DRAFT' WHERE OrderNo='S3-ORDER'",51307)
        reset()
        query(db,"UPDATE dbo.OrderLine SET ListPrice=UnitPrice,DiscountRate=0 WHERE OrderNo IN ('S3-ORDER','S3-Q')")
        success('同一语句完成两单，触发器逐商品扣减',
                "UPDATE dbo.ShopOrder SET Status='COMPLETED',EmployeeCode='E001',StockApplied=1,PaidAmount=CASE OrderNo WHEN 'S3-ORDER' THEN 12 ELSE 7 END WHERE OrderNo IN ('S3-ORDER','S3-Q')",
                [[8,7],2,'COMPLETED','COMPLETED'],lambda s:[stocks(s),len(s['audit']),state(s,'S3-ORDER')['Status'],state(s,'S3-Q')['Status']])
        reset()
        query(db,"UPDATE dbo.OrderLine SET ListPrice=UnitPrice,DiscountRate=0.5,UnitPrice=3 WHERE OrderNo='S3-ORDER'")
        reject('直接写入与政策不符的折扣',"UPDATE dbo.ShopOrder SET Status='COMPLETED',EmployeeCode='E001',StockApplied=1,PaidAmount=6 WHERE OrderNo='S3-ORDER'",51309)
        reset()
        query(db,"INSERT dbo.OrderLine(OrderNo,LineNumber,ProductCode,Quantity,UnitPrice) VALUES ('S3-ORDER',2,'D002',9,7)")
        reject('已扣 P 后 Q 缺货，整单回滚',complete,51306)
        reject('订单编号不存在',"EXEC dbo.usp_CompleteOrder 'X','E001'",51104)
        query(db,"DELETE dbo.OrderLine WHERE OrderNo='S3-ORDER'")
        reject('空明细订单',complete,51308)
        reset()
        query(db,"INSERT dbo.RestockLine VALUES('S3-P','D002',3)")
        receive="EXEC dbo.usp_Receive 'S3-P','E003'"
        success('多商品补货提交',receive,[[15,11],'RECEIVED',True,2],lambda s:[stocks(s),s['receipts'][0]['Status'],s['receipts'][0]['ReceivedAt'] is not None,len(s['audit'])])
        reject('同一补货单重复入库',receive,51311)
        reset()
        query(db,"CREATE OR ALTER TRIGGER dbo.tr_S3_TestFault ON dbo.Restock AFTER UPDATE AS BEGIN IF EXISTS(SELECT 1 FROM inserted WHERE Status='RECEIVED' AND ReceiptNo='S3-P') THROW 51390,N'实验故障：库存写入后、单据提交前',1; END")
        try: reject('入库已写库存，提交前故障',receive,51390)
        finally: query(db,'DROP TRIGGER dbo.tr_S3_TestFault')
        for label,items in [('非正补货量','[{"product_code":"D001","quantity":0}]'),('商品无效','[{"product_code":"X","quantity":2}]'),('空补货单','[]')]:
            reject(label,"EXEC dbo.usp_CreateReceipt 'S3-BAD','E003',N'"+items+"'",51310)
        reject('无效入库编号',"EXEC dbo.usp_Receive NULL,'E003'",51311)
        for root,ids in [(1,[1,2,3,4,5,6,7]),(2,[2,4,5]),(4,[4]),(99,[])]:
            check('递归分类 '+str(root),'EXEC dbo.usp_CategoryTree '+str(root),ids,lambda x:[v['CategoryId'] for v in x[0]])
        batches=re.split(r'^GO\s*$',(SQL/'window_query.sql').read_text(encoding='utf-8'),flags=re.M)
        for title,sql,col,expected in zip(['销量并列排名','逐日累计销售额','最近三笔平均实收'],batches,['SalesRank','RunningAmount','Last3Average'],[[1,2,3,3],[31,35,55,86],[19,Decimal('15.50'),Decimal('11.67'),12,15,17]]):
            check(title,sql,expected,lambda x:[r[col] for r in x[0]])
        dump(a.out/'业务与查询.json',events)
        print('PASS',len(events),'business and query cases')
    finally:
        execute_script(db,SQL/'concurrency/cleanup.sql')
        db.close()

if __name__=='__main__': run(options())
