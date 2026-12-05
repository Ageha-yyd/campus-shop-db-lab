"""执行随包 A/B 脚本；根据 DMV 中的真实等待关系决定何时放行。"""
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Lock

import pyodbc
from stage3.tools.verify import query, dump, options, snapshot
from stage3.tools.install import SQL, connection
from stage2.tools.setup import execute_script

LAB=SQL/'concurrency'
CASES=['write_commit','write_rollback','dirty','committed','nonrepeat','repeatable','deadlock','ordered','oversell']


def run(a):
    observer=connection(a.server,a.database)
    evidence=[]
    try:
        for case in CASES:
            execute_script(observer,LAB/'init.sql')
            con={k:connection(a.server,a.database) for k in 'AB'}
            try:
                for c in con.values(): c.execute('SET LOCK_TIMEOUT 20000')
                ids={k:c.execute('SELECT @@SPID').fetchval() for k,c in con.items()}
                assert ids['A']!=ids['B']
                steps={}
                for side in 'AB':
                    for batch in re.split(r'^GO\s*$',(LAB/f'{case}_{side}.sql').read_text(encoding='utf-8'),flags=re.M):
                        step=re.search(r'-- STEP ([AB]\d)',batch)
                        if step: steps[step[1]]=batch
                        elif batch.strip():query(con[side],batch)
                meta=query(observer,"SELECT CONVERT(varchar(100),SERVERPROPERTY('ProductVersion')) AS Version,DB_NAME() DBName,is_read_committed_snapshot_on RCSI FROM sys.databases WHERE name=DB_NAME()")[0][0]
                initial=snapshot(observer)
                trace=[]
                lock=Lock()
                def log(**fields):
                    with lock:
                        trace.append(dict(at=datetime.now(timezone.utc).isoformat(),**fields))
                def execute(step):
                    side=step[0]
                    log(step=step,event='start',session=ids[side],sql=steps[step])
                    try:
                        rows=query(con[side],steps[step])
                    except pyodbc.Error as e:
                        log(step=step,event='error',session=ids[side],message=str(e))
                        raise
                    log(step=step,event='end',session=ids[side],rows=rows)
                    return rows
                def wait_for(waiter,holder):
                    until=time.monotonic()+8
                    while time.monotonic()<until:
                        req=query(observer,'SELECT session_id,blocking_session_id,wait_type,wait_resource FROM sys.dm_exec_requests WHERE session_id=? AND blocking_session_id=?',ids[waiter],ids[holder])[0]
                        if req:
                            sql=(LAB/'observe.sql').read_text(encoding='utf-8').replace('@A int=0,@B int=0',f'@A int={ids["A"]},@B int={ids["B"]}')
                            sets=query(observer,sql)
                            log(event='lock snapshot',requests=sets[0],locks=sets[1],inventory_keys=sets[2])
                            return
                        time.sleep(.04)
                    raise AssertionError(f'{case}: 未观察到 {waiter} 等待 {holder}')
                def expected_error(future,code):
                    try: future.result(25)
                    except pyodbc.Error as e:
                        assert str(code) in str(e),(case,e)
                    else: raise AssertionError(f'缺少错误 {code}')
                with ThreadPoolExecutor(2) as pool:
                    execute('A1')
                    if case=='deadlock':
                        execute('B1')
                        af=pool.submit(execute,'A2')
                        wait_for('A','B')
                        expected_error(pool.submit(execute,'B2'),1205)
                        af.result(25)
                    elif case in ('dirty','nonrepeat') or (case=='committed' and meta['RCSI']):
                        execute('B1');execute('A2')
                        if 'B2' in steps:execute('B2')
                    else:
                        bf=pool.submit(execute,'B1')
                        wait_for('B','A')
                        execute('A2')
                        if case=='oversell':expected_error(bf,51306)
                        else:bf.result(25)
                final=snapshot(observer)
                reads=[s['rows'][0][0]['Quantity'] for s in trace if s.get('rows') and s['rows'][0] and 'Quantity' in s['rows'][0][0]]
                stock=[r['Quantity'] for r in final['inventory']]
                expect={'write_commit':[13,8],'write_rollback':[15,8],'dirty':[10,8],'committed':[10,8],'nonrepeat':[15,8],'repeatable':[15,8],'deadlock':[8,7],'ordered':[13,10],'oversell':[4,8]}[case]
                assert stock==expect,(case,expect,stock)
                want={'dirty':[15,10],'committed':[10],'nonrepeat':[10,15],'repeatable':[10,10]}.get(case,[])
                assert reads==want,(case,want,reads)
                orders={r['OrderNo']:r['Status'] for r in final['orders']}
                receipts={r['ReceiptNo']:r['Status'] for r in final['receipts']}
                assert (orders['S3-ORDER']=='COMPLETED')==(case in ('write_commit','ordered','deadlock'))
                assert (orders['S3-Q']=='COMPLETED')==(case in ('ordered','deadlock'))
                assert (receipts['S3-P']=='RECEIVED')==(case in ('write_commit','write_rollback','nonrepeat','repeatable','ordered'))
                assert (receipts['S3-RQ']=='RECEIVED')==(case=='ordered')
                assert orders['S3-SIX-B']=='DRAFT' and (orders['S3-SIX-A']=='COMPLETED')==(case=='oversell')
                sessions={}
                for side,c in con.items():
                    info=query(c,'SELECT @@SPID SPID,@@TRANCOUNT OpenTransactions,transaction_isolation_level IsolationLevel FROM sys.dm_exec_sessions WHERE session_id=@@SPID')[0][0]
                    assert info['OpenTransactions']==0
                    sessions[side]=info
                evidence.append(dict(case=case,environment=meta,sessions=sessions,trace=trace,initial=initial,final=final,reads=reads,expected_stock=expect,actual_stock=stock))
                print('PASS',case,stock,reads,flush=True)
            finally:
                for c in con.values():c.close()
        dump(a.out/'双会话并发.json',evidence)
    finally:
        execute_script(observer,LAB/'cleanup.sql')
        observer.close()

if __name__=='__main__': run(options())
