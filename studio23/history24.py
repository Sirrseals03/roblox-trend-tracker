"""Rebuild analytical history from raw files without changing existing readers."""
import duckdb
from pathlib import Path
import json
root=Path('history24')
root.mkdir(exist_ok=True)
db=duckdb.connect(str(root/'history.duckdb'))
db.execute("SET threads=2")
manifest={}
for name in ['rollups','snapshots']:
    files=sorted(str(f) for f in Path('data',name).glob('*/*/*.csv*') if f.name.endswith(('.csv','.csv.gz')) and f.stat().st_size)
    if not files: raise RuntimeError(name)
    db.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM read_csv(?,header=true,all_varchar=true,union_by_name=true)",[files])
    key='date' if name=='rollups' else 'ts'
    count=db.execute(f'SELECT count(*) FROM {name}').fetchone()[0]
    if not count:raise ValueError(name)
    target=f'history24/{name}.parquet'
    db.execute(f"COPY {name} TO '{target}' (FORMAT PARQUET,COMPRESSION ZSTD)")
    if count!=db.execute(f"SELECT count(*) FROM read_parquet('{target}')").fetchone()[0]:raise RuntimeError('row count mismatch')
    manifest[name]={'files':len(files),'rows':count}
db.execute("""CREATE OR REPLACE VIEW daily_ccu AS SELECT universe_id,CAST(date AS DATE) AS day,
 CAST(avg_ccu AS DOUBLE) AS average_ccu,CAST(samples AS INTEGER) AS readings FROM rollups""")
db.execute('SELECT max(day),sum(readings),avg(average_ccu) FROM daily_ccu').fetchall()
db.close()
(root/'manifest.json').write_text(json.dumps(manifest,indent=2))
print(manifest)
