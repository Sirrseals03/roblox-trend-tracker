"""Tracker 2.4.0 • observations only. No training or model selection."""
import os
from studio23.observations import read_day, summarize, MIN_SLOTS
from datetime import timedelta
from tracker import storage as st
from tracker.http import Http
from tracker.sources import roblox

CCU=200
DAYS=7

def slot(ts):
    return ts[:13]+('00' if ts[14:16]<'30' else '30')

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
    active=set(ids)
    today,_=summarize(read_day(day),active)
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
        dates={}
        eligible={}
        streak_ids=active.copy()
        for i in range(8):
            key=str(now.date()-timedelta(days=i))
            dates[key],daily=summarize(read_day(key),active)
            ids_ok={uid for uid,(_,n) in daily.items() if n>=MIN_SLOTS and uid in active}
            eligible[key]=len(ids_ok)
            if i:
                streak_ids.intersection_update(ids_ok)
        report=health(now,len(ids),dates)
        report['eligible_games_7d']=len(streak_ids)
        for row in report['days']:
            row['eligible_games']=eligible[row['day']]
        st.REPORTS.mkdir(exist_ok=True)
        st.save_json(st.REPORTS/'coverage.json',report)
        lines=['# Tracker 2.4.0 | Collection health','',f"Updated {report['updated']} · {len(ids):,} active games",
               '',f"**{report['qualified_days']}/7 qualifying UTC days** · Training gate "+('open' if report['ready'] else 'closed'),
               '','UTC day | Valid slots / 48 | Missed completed slots | Games with 40+ slots','---|---:|---:|---:']
        for r in report['days']:
            lines.append(f"{r['day']} | {r['slots']} | {len(r['missing_utc'])} | {r['eligible_games']:,}")
        lines+=['',f"**{len(streak_ids):,} active games** have 40+ readings on each of the last seven completed UTC days.",
                'Each poll must cover 90% of the current active roster. Only the first valid reading per game per half-hour counts.',
                '','A qualifying day has at least 40 distinct half-hour readings. Today remains provisional.',
                'The success target is 200+ average CCU on each of seven consecutive days. Sparse records stay unknown.',
                '','[Missing UTC slots](coverage.json)']
        md='\n'.join(lines)+'\n'
        (st.REPORTS/'coverage.md').write_text(md,encoding='utf8')
        if os.getenv('GITHUB_STEP_SUMMARY'):
            with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:f.write(md)
        print(md)
        if not report['ready']:print('::warning::Insufficient sampling history. Model development remains gated.')

if __name__=='__main__':run()
