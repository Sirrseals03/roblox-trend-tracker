"""Append-only local event log. No training, inference, or fabricated forecasts."""
import json, os
from pathlib import Path
from datetime import datetime,timezone,timedelta
from studio23.pulse import success,DAYS

HORIZONS=(7,14,30,60,90)

def append(root,event):
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    # Exclusive creation prevents a retry or competing process replacing a forecast.
    path=root/(event['id']+'.json')
    data=json.dumps(event,sort_keys=True,allow_nan=False)+'\n'
    with path.open('x',encoding='utf8') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    return event

def issue(root,uid,model,horizon,probability,bounds,factors,coverage):
    import uuid
    now=datetime.now(timezone.utc)
    from studio23.observations import MIN_SLOTS
    days=coverage.get('days', [])
    if (not coverage.get('ready') or len(days)!=DAYS+1
            or days[-1]['day']!=str(now.date())
            or any(row['day']!=str(now.date()-timedelta(days=DAYS-i))
                   or not MIN_SLOTS<=row.get('slots',0)<=48
                   for i,row in enumerate(days[:-1]))):
        raise ValueError('Coverage gate closed or stale')
    if not str(uid).isdigit() or not model or horizon not in HORIZONS or not 0<=probability<=1:
        raise ValueError('Invalid prediction')
    if len(bounds)!=3 or not 0<=bounds[0]<=bounds[1]<=bounds[2] or len(factors)!=5:
        raise ValueError('Require ordered CCU range and five factors')
    return append(root,dict(id=uuid.uuid4().hex,kind='forecast',uid=str(uid),model=model,
        issued=now.isoformat(),horizon=horizon,probability=probability,bounds=bounds,factors=factors,
        target='200+ daily average CCU for seven consecutive days within horizon'))

def outcome(days):
    windows=[success(days[i:i+DAYS]) for i in range(len(days)-DAYS+1)]
    if True in windows:return True
    if not windows or None in windows:return None
    return False

def grade(root,forecast_id,daily):
    # daily maps ISO date to (mean CCU, distinct half-hour slots) for this game.
    import uuid
    root=Path(root)
    key=uuid.UUID(forecast_id).hex
    entry=json.loads((root/(key+'.json')).read_text())
    now=datetime.now(timezone.utc)
    issued=datetime.fromisoformat(entry['issued']).date()
    if now.date()<=issued+timedelta(days=entry['horizon']):
        raise ValueError('Outcome window is still open')
    values=[daily.get(str(issued+timedelta(days=i))) for i in range(1,entry['horizon']+1)]
    return append(root,dict(id=key+'-grade',kind='grade',forecast=key,graded=now.isoformat(),
                            outcome=outcome(values)))
