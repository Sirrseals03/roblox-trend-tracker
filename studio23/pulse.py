"""Tracker 2.4.0 • observations only. No training or model selection."""
from collections import Counter
import csv, gzip, json, os
from datetime import timedelta
from pathlib import Path
from tracker import storage as st
from tracker.http import Http
from tracker.sources import roblox

MIN_SLOTS=40
CCU=200
DAYS=7

def slot(ts):
    return ts[:13]+('00' if ts[14:16]<'30' else '30')

def coverage(day):
    file=st.day_path('snapshots',day)
    if not file.exists(): file=Path(str(file)+'.gz')
    if not file.exists(): return {}
    # Per timestamp and universe, so a repeated write never inflates the count.
    stamps={}
    with (gzip.open if file.suffix=='.gz' else open)(file,'rt',newline='',encoding='utf8') as f:
        for r in csv.DictReader(f):
            ts=r['ts']
            if ts[:10]==day and r['playing'].isdigit() and r['universe_id'].isdigit():
                stamps.setdefault(ts,set()).add(r['universe_id'])
    return {t:len(ids) for t,ids in stamps.items()}

def valid(stamps,expected):
    return {slot(t) for t,n in stamps.items() if n>0 and n*10>=9*expected}

def success(values):
    """Seven most recent consecutive calendar days, each (mean, distinct slots)."""
    if len(values)!=DAYS or any(v is None or v[1]<MIN_SLOTS for v in values): return None
    return all(v[0]>=CCU for v in values)

def health(now,active,dates):
    rows=[]
    today=now.date()
    for offset in range(7,-1,-1):
        day=str(today-timedelta(days=offset))
        stamps=dates.get(day,{})
        expected=active
        good=valid(stamps,expected)
        due=48 if offset else now.hour*2+now.minute//30
        missed=[f'{i//2:02}:{i%2*30:02}' for i in range(due)
                if f'{day}T{i//2:02}{i%2*30:02}' not in good]
        rows.append(dict(day=day,slots=len(good),missing_utc=missed,readings=len(stamps)))
    streak=0
    for r in reversed(rows[:-1]):
        if r['slots']<MIN_SLOTS: break
        streak+=1
    return dict(updated=st.iso(now),active=active,days=rows,qualified_days=streak,
                ready=streak==7,success_ccu=CCU,hold_days=DAYS)

def sample(now,ids,stamps,request):
    ts=st.iso(now)
    if not ids: raise ValueError('No active games')
    if slot(ts) in valid(stamps,len(ids)): return 'already covered'
    details=request(ids)
    batch=[]
    for uid in ids:
        g=details.get(uid,{})
        if type(g.get('playing')) is not int or g['playing']<0: continue
        batch.append(dict(ts=ts,universe_id=uid,playing=g['playing'],
                          visits=g.get('visits',''),favorites=g.get('favoritedCount','')))
    if len(batch)*10<len(ids)*9: raise ValueError(f'Partial response {len(batch)}/{len(ids)}')
    st.append_rows(st.day_path('snapshots',ts[:10]),st.SNAPSHOT_FIELDS,batch)
    stamps[ts]=len(batch)
    return f'{len(batch)}/{len(ids)} games'

def run():
    now=st.now_utc()
    ids=sorted({r['universe_id'] for r in st.read_rows(st.DATA/'game_status.csv') if r['active']=='1'})
    day=str(now.date())
    today=coverage(day)
    cfg=st.settings()
    http=Http(cfg['user_agent'],max(1.0,cfg['request_interval_sec']),500,deadline_sec=720)
    try:
        result=sample(now,ids,today,lambda keys:roblox.game_details(http,keys))
        if result!='already covered':
            st.log_run('pulse',True,today[st.iso(now)],http.count,result)
        print(result)
    except Exception as exc:
        st.log_run('pulse',False,0,http.count,str(exc) if isinstance(exc,ValueError) and str(exc).startswith('Partial response') else type(exc).__name__)
        raise
    finally:
        dates={day:today}
        for i in range(1,8):
            key=str(now.date()-timedelta(days=i))
            dates[key]=coverage(key)
        report=health(now,len(ids),dates)
        st.REPORTS.mkdir(exist_ok=True)
        st.save_json(st.REPORTS/'coverage.json',report)
        lines=['# Tracker 2.4.0 | Collection health','',f"Updated {report['updated']} · {len(ids):,} active games",
               '',f"**{report['qualified_days']}/7 qualifying UTC days** · Training gate "+('open' if report['ready'] else 'closed'),
               '','UTC day | Valid slots / 48 | Missed completed slots','---|---:|---:']
        for r in report['days']:
            lines.append(f"{r['day']} | {r['slots']} | {len(r['missing_utc'])}")
        lines+=['','A qualifying day has at least 40 distinct half-hour readings. Today remains provisional.',
                'The success target is 200+ average CCU on each of seven consecutive days. Sparse records stay unknown.',
                '','[Missing UTC slots](coverage.json)']
        md='\n'.join(lines)+'\n'
        (st.REPORTS/'coverage.md').write_text(md,encoding='utf8')
        if os.getenv('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:f.write(md)
        print(md)
        if not report['ready']:print('::warning::Insufficient sampling history. Model development remains gated.')

if __name__=='__main__':run()
