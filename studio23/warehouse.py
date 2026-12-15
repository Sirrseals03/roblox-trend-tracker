"""Local history and rolling forecast evaluation, Python 3.10+."""
import csv,gzip,json,sqlite3,os,statistics
from pathlib import Path
from datetime import date,timedelta
from tracker2 import rows,prepare
from discover import history

def ingest(root,db,day):
    day=date.fromisoformat(day)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS daily(day TEXT, uid TEXT, samples INTEGER, avg REAL, peak INTEGER, PRIMARY KEY(day,uid)) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS catalog(uid TEXT PRIMARY KEY,name TEXT,place TEXT,genre TEXT,creator TEXT);
    CREATE TABLE IF NOT EXISTS reports(day TEXT,uid TEXT,metrics TEXT,PRIMARY KEY(day,uid)) WITHOUT ROWID;
    """)
    with db:
        for path in sorted((root/'data/rollups').glob('*/*/*.csv*')):
            if not path.name.endswith(('.csv','.csv.gz')):continue
            d=path.name[:10]
            if date.fromisoformat(d)>=day:continue
            with (gzip.open if path.suffix=='.gz' else open)(path,'rt',encoding='utf-8-sig',newline='') as f:
                batch=[]
                for r in csv.DictReader(f):
                    if r['date']!=d or not r['universe_id'].isdigit():raise ValueError(path)
                    batch.append((d,r['universe_id'],int(r['samples']),float(r['avg_ccu']),int(r['peak_ccu'])))
                if batch:
                    db.execute('DELETE FROM daily WHERE day=?',(d,))
                    db.executemany('INSERT INTO daily VALUES (?,?,?,?,?)',batch)
        creators={}
        for r in rows(root/'creators.csv' if (root/'creators.csv').exists() else root/'data/games.csv'):
            uid=r['universe_id']
            creators[uid]=r.get('creator') or r['creator_type']+r['creator_id']
            if r.get('name'):db.execute('INSERT OR REPLACE INTO catalog VALUES (?,?,?,?,?)',(uid,r['name'],r['root_place_id'],r.get('genre',''),creators[uid]))
        for r in rows(root/'reports/game_metrics.csv'):
            uid=r['universe_id']
            db.execute('INSERT OR REPLACE INTO catalog VALUES (?,?,?,?,?)',(uid,r['name'],r['root_place_id'],r['genre'],creators.get(uid)))
            db.execute('INSERT OR REPLACE INTO reports VALUES (?,?,?)',(day.isoformat(),uid,json.dumps(r)))
    db.execute('CREATE INDEX IF NOT EXISTS by_game ON daily(uid,day)')

def evaluate(db,day):
    end=date.fromisoformat(day)
    start=date.fromisoformat(db.execute('select min(day) from daily').fetchone()[0])
    tests=[]
    while end-start>=timedelta(days=21):
        bounds=[(end-timedelta(days=i)).isoformat() for i in (21,14,7,0)]
        q="""SELECT uid,avg(case when day<? then avg end),avg(case when day>=? and day<? then avg end),
        avg(case when day>=? then avg end) FROM daily WHERE day>=? and day<? and samples>0 GROUP BY uid HAVING count(*)=21"""
        err=[]
        for uid,a,b,c in db.execute(q,(bounds[1],bounds[1],bounds[2],bounds[2],bounds[0],bounds[3])):
            if 50<=a<=5000 and 50<=b<=5000 and b>=a*1.15:
                err.append((abs(c-b),abs(c-(b+.25*(b-a)))))
        if err:tests.append([bounds[2],len(err),*[round(statistics.mean(col),2) for col in zip(*err)]])
        end-=timedelta(days=7)
    return tests

def parquet(path):
    import duckdb
    src=sqlite3.connect(path)
    dest=duckdb.connect(str(path.with_suffix('.duckdb')))
    for table in ('daily','catalog','reports'):
        cur=src.execute('select * from '+table)
        cols=[r[0] for r in cur.description]
        kind={'avg':'DOUBLE','samples':'INTEGER','peak':'BIGINT'}
        dest.execute('CREATE OR REPLACE TABLE '+table+' ('+','.join('"'+k+'" '+kind.get(k,'VARCHAR') for k in cols)+')')
        while batch:=cur.fetchmany(5000):
            dest.execute('INSERT INTO '+table+' SELECT '+','.join('unnest(?)' for k in cols),[list(x) for x in zip(*batch)])
        target=str(path.with_name(table+'.parquet')).replace("'","''")
        dest.execute(f"COPY {table} TO '{target}' (FORMAT PARQUET)")
        assert dest.execute(f"SELECT count(*) FROM read_parquet('{target}')").fetchone()==src.execute('select count(*) from '+table).fetchone()
    dest.close()
    src.close()
