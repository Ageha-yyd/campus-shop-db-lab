"""从 SQL Server 自带的 system_health 会话导出本次测试的死锁图。"""
import json
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from stage3.tools.verify import options
from stage3.tools.install import connection

def export(a):
    case=next(c for c in json.loads((a.out/'双会话并发.json').read_text(encoding='utf-8')) if c['case']=='deadlock')
    since=datetime.fromisoformat(case['trace'][0]['at'])
    ids={str(x['SPID']) for x in case['sessions'].values()}
    db=connection(a.server,a.database)
    try:
        for _ in range(12):
            rows=db.execute("""SELECT n.value('@timestamp','varchar(40)'), CONVERT(nvarchar(max),n.query('(data/value/deadlock)[1]'))
                 FROM (SELECT CAST(t.target_data AS xml) payload FROM sys.dm_xe_session_targets t
                 JOIN sys.dm_xe_sessions s ON s.address=t.event_session_address
                 WHERE s.name='system_health' AND t.target_name='ring_buffer') d
                 CROSS APPLY payload.nodes('/RingBufferTarget/event[@name="xml_deadlock_report"]') x(n)""").fetchall()
            for stamp,data in reversed(rows):
                stamp=datetime.fromisoformat(stamp.replace('Z','+00:00')).replace(tzinfo=timezone.utc)
                if not -1 <= (stamp-since).total_seconds() < 45: continue
                root=ET.fromstring(data)
                procs=root.findall('process-list/process')
                if {p.get('spid') for p in procs}!=ids or any(p.get('currentdbname')!=a.database for p in procs): continue
                for p in procs:
                    for attr in ('hostname','hostpid','loginname','clientapp'):
                        p.attrib.pop(attr,None)
                ET.indent(root)
                ET.ElementTree(root).write(a.out/'死锁图.xdl',encoding='utf-8',xml_declaration=True)
                print('PASS matched native deadlock graph',stamp.isoformat());return
            time.sleep(1)
        raise RuntimeError('system_health 中未取得匹配事件；请检查权限或使用随包的 DMV 锁记录。')
    finally: db.close()

if __name__=='__main__': export(options())
