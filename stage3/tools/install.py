"""新建独立 SQL Server v1.0 基线，再原子升级至 v2.0。"""
import argparse
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import pyodbc
from stage2.tools.setup import execute_script

STAGE = Path(__file__).resolve().parents[1]
ROOT = STAGE.parent
SQL = STAGE / 'sql'
FILES = ['schema', 'function', 'procedure', 'order_transaction', 'restock_transaction',
         'trigger', 'recursive_query', 'web_access']


def connection(server, database):
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,100}', database):
        raise ValueError('Invalid database name')
    conn = pyodbc.connect('DRIVER={ODBC Driver 18 for SQL Server};SERVER='+server+
                          ';Trusted_Connection=yes;Encrypt=yes;TrustServerCertificate=yes;DATABASE='+database,
                          autocommit=True, timeout=8)
    conn.execute('SET ANSI_WARNINGS ON; SET ARITHABORT ON; SET XACT_ABORT ON; SET NOCOUNT ON')
    return conn


def install(server, database, env):
    if env.exists():
        raise FileExistsError(f'已有连接配置，请另选 --env-file: {env}')
    env.parent.mkdir(parents=True,exist_ok=True)
    # 全部 v2.0 对象提交后才发布连接配置，避免启动器误连半成品库。
    with tempfile.TemporaryDirectory(dir=env.parent) as pending:
        staged_env=Path(pending)/'connection.env'
        subprocess.run([sys.executable,'-m','stage2.tools.setup','--from-scripts','--server',server,
                        '--database',database,'--env-file',str(staged_env),'--result-dir',str(env.parent/'install')],
                       cwd=ROOT, check=True)
        db=connection(server,database)
        try:
            db.execute('BEGIN TRAN')
            for name in FILES:
                execute_script(db,SQL/(name+'.sql'))
            db.execute("INSERT dbo.SchemaVersion(Version) VALUES('2.0'); COMMIT")
        except Exception:
            db.execute('IF @@TRANCOUNT>0 ROLLBACK')
            raise
        finally:
            db.close()
        staged_env.rename(env)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--server',default=r'.\SQLEXPRESS')
    parser.add_argument('--database',default='MilkTeaShopV20_Demo')
    parser.add_argument('--env-file',type=Path,default=STAGE/'.env')
    args=parser.parse_args()
    install(args.server,args.database,args.env_file.resolve())
