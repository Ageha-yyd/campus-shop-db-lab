"""实际 Edge 访问 v2.0 的 Flask 服务，截图并从 SQL 独立复核。"""
import json
import os
from threading import Thread
from pathlib import Path
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, expect
from werkzeug.serving import make_server
from stage3.web.app import create_app
from stage3.tools.install import connection, STAGE, ROOT, SQL
from stage3.tools.verify import query, dump
from stage2.tools.setup import execute_script
import argparse

def run(env,out):
    load_dotenv(env,override=True)
    dbname=os.environ['DB_NAME']
    if not (dbname.startswith('MilkTeaShopV20') and dbname.endswith('_Test')): raise ValueError('需要独立测试库')
    accounts=json.loads((ROOT/'stage2/private'/(dbname+'_accounts.json')).read_text())
    db=connection(os.environ['DB_SERVER'],dbname)
    app=create_app()
    server=make_server('127.0.0.1',0,app)
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    shots=out/'截图';shots.mkdir(parents=True,exist_ok=True)
    record=[]
    order=None
    try:
        execute_script(db,SQL/'concurrency/init.sql')
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='msedge',headless=True)
            page=browser.new_page(viewport={'width':1200,'height':860},device_scale_factor=1)
            page.set_default_timeout(12000)
            page.goto(f'http://127.0.0.1:{server.server_port}')
            def login(name):
                page.locator('[name=username]').fill(name)
                page.locator('[name=password]').fill(accounts[name])
                page.locator('#login-form button').click()
                expect(page.locator('#identity')).to_contain_text(name)
                expect(page.locator('#notice')).to_have_text('登录成功')
            login('admin')
            page.locator('[data-tab=sales]').click()
            page.locator('[name=start]').fill('2026-10-01')
            page.locator('[name=end]').fill('2026-10-04')
            page.locator('#sales-range button').click()
            expect(page.locator('#sales-total')).to_contain_text('86.00')
            page.locator('#sales-page').screenshot(path=shots/'01-销售查询.png')
            record.append(['日期销售',page.locator('#sales-total').inner_text()])
            page.locator('[data-tab=inventory]').click()
            expect(page.locator('#inventory-table')).to_contain_text('珍珠奶茶')
            page.locator('#inventory-table').screenshot(path=shots/'02-库存建议.png')
            stock=page.locator('#stock-form')
            stock.locator('[name=product_code]').fill('D001');stock.locator('[name=quantity]').fill('11');stock.locator('button').click()
            expect(page.locator('#notice')).to_contain_text('库存已保存')
            audit=query(db,"SELECT TOP 1 BeforeQty,AfterQty,Actor,Reason FROM dbo.StockAudit WHERE ProductCode='D001' ORDER BY AuditId DESC")[0][0]
            assert list(audit.values())==[10,11,'E003','门店盘点']
            record.append(['Web 盘点',audit])
            f=page.locator('#receipt-form')
            f.locator('[name=number]').fill('S3-WEB');f.locator('[name=product]').fill('D001');f.locator('[name=quantity]').fill('5')
            f.locator('button').click()
            row=page.locator('#receipts tr').filter(has_text='S3-WEB')
            expect(row).to_contain_text('待入库')
            page.locator('#receipts').screenshot(path=shots/'03-待入库.png')
            row.get_by_role('button',name='确认入库').click()
            expect(row).to_contain_text('已入库')
            page.locator('#receipts').screenshot(path=shots/'04-已入库.png')
            assert db.execute("SELECT Quantity FROM dbo.Inventory WHERE ProductCode='D001'").fetchval()==16
            record.append(['登记与确认入库',row.inner_text(),16])
            page.locator('#logout').click();login('customer')
            page.locator('[data-tab=orders]').click()
            page.locator('#line-editor input').fill('2');page.locator('#order-form button[type=submit]').click()
            expect(page.locator('#order-detail')).to_contain_text('WEB-')
            order=page.locator('#order-detail h3').inner_text().split()[-1]
            assert not page.locator('#sales-tab').is_visible()
            assert db.execute("SELECT Quantity FROM dbo.Inventory WHERE ProductCode='D001'").fetchval()==16
            record.append(['会员保存草稿',order,16])
            page.locator('#logout').click();login('clerk')
            page.locator('[data-tab=orders]').click()
            row=page.locator('#orders-table tr').filter(has_text=order)
            row.get_by_role('button',name='确认',exact=True).click()
            expect(row).to_contain_text('11.40')
            row.get_by_role('button',name='查看').click()
            expect(page.locator('#order-detail')).to_contain_text('5%')
            page.locator('#order-detail').screenshot(path=shots/'05-成交折扣.png')
            assert db.execute("SELECT Quantity FROM dbo.Inventory WHERE ProductCode='D001'").fetchval()==14
            record.append(['店员确认',page.locator('#order-detail').inner_text(),14])
            dump(out/'页面验收.json',record)
            browser.close()
    finally:
        server.shutdown();thread.join(5)
        if order:
            query(db,'BEGIN TRAN; DELETE dbo.OrderLine WHERE OrderNo=?; DELETE dbo.ShopOrder WHERE OrderNo=?; COMMIT;',order,order)
        execute_script(db,SQL/'concurrency/cleanup.sql');db.close()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--env-file',required=True,type=Path)
    p.add_argument('--out',type=Path,default=STAGE/'result')
    args=p.parse_args()
    run(args.env_file,args.out)
