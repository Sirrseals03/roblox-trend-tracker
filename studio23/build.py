"""Regenerate the dashboard and database from a Tracker 1 checkout."""
import argparse,sqlite3,json,csv,subprocess,time
from pathlib import Path
from datetime import date,timedelta
from warehouse import ingest,parquet,evaluate
from tracker2 import prepare,rows
from discover import discover,history,confirmed,phrases
BASE=Path(__file__).resolve().parent
# Original design prompts, each scoped to a single prototype.
IDEAS={
'grapple':('Hookline Express','Swing a parcel through a depot window. Release at the right angle to land on a moving cart.','A clean delivery adds a cart to the train. Miss and retry instantly.','One pivot, three carts, one button','Medium','Do players retry to beat their longest delivery streak?'),
'snake':('Ribbon Relay','Steer a growing ribbon around pegs to enclose patches of color.','Bank each patch for points and spend ribbon length. Risk a longer route for a bigger patch.','One grid, three colors, no online play','Small','Do players trade a safe capture for a larger loop?'),
'playground':('Domino Depot','Place three spring pads to guide a rolling parcel through a tiny warehouse.','Watch the run, move one pad and try to beat par.','One room, three pads, reset button','Medium','Do players tweak the route after their first win?'),
'avatar':('Mirror Minute','Study a silhouette, then recreate its outfit from memory.','Reveal the two poses side by side and replay for a closer match.','One mannequin, six accessories','Small','Does the reveal encourage a second attempt?'),
'chess':('Knight Courier','Deliver letters on a shifting chessboard using only knight moves.','Each stop gives a new address and closes a square. Stretch the route before getting stuck.','One board, one piece, seeded routes','Small','Do players replay the same route to improve?'),
'cat':('Purr Patrol','Listen for a missing cat hiding among market stalls. Track its echo with an optional visual meter.','Return the cat and start a faster search with a new hiding spot.','One market, eight hiding spots','Small','Can new players locate a cat without instructions?'),
'ragdoll':('Soft Landing','Bounce a floppy mascot onto a parade float with one timed trampoline press.','Score the landing, adjust timing and try a moving float.','One rig, one trampoline, one float','Medium','Do misses feel funny and recoverable?'),
'tower':('Lift Logic','Slide a floor into place to extend a moving elevator route.','Every passenger delivered speeds up the next floor.','One shaft, reusable floors','Small','How far does a first-time player get?'),
'defense':('Garden Night Watch','Redirect a single lamp to keep three seedlings warm as frost moves across the garden.','Each sunrise unlocks a new weather pattern.','Three pots, one lamp, timed waves','Small','Do players change their strategy on wave two?'),
'battlegrounds':('Tile Rush','Race a ghost to claim tiles by tracing paths across a shrinking arena.','Finish a lap, bank territory and challenge the best route.','One arena, recorded ghost, no matchmaking','Medium','Does a ghost create a reason to race again?')}
def ideas(g):
    ref,base,count,leads=discover(g)
    result=[]
    for t in leads:
        k=t['term']
        if k not in IDEAS:continue
        result.append(dict(term=k,brief=IDEAS[k],n=t['n'],median=t['median'],after=t['after'],
            wins=[[r['name'],r['place'],r['growth']] for r in t['wins']],tier=t['tier']))
    return sorted(result,key=lambda t:(t['median']<=0,-t['after'],-len(t['wins']),-t['median']))

def build(root,out,export=False):
    day=json.loads((root/'reports/trends.json').read_text(encoding='utf8'))['as_of'][:10]
    out.mkdir(exist_ok=True,parents=True)
    path=out/'history.sqlite'
    db=sqlite3.connect(path)
    ingest(root,db,day)
    games=prepare(root,day)
    history(root,day,games)
    winners={r['id'] for r in games if confirmed(r)}
    stats=db.execute('select min(day),max(day),count(distinct day),count(*),count(distinct uid) from daily where day<?',(day,)).fetchone()
    tests=evaluate(db,day)
    last={}
    for uid,d,v in db.execute('select uid,day,avg from daily where day>=? and day<?',((date.fromisoformat(day)-timedelta(days=14)).isoformat(),day)):
        last.setdefault(uid,[None]*14)[14-(date.fromisoformat(day)-date.fromisoformat(d)).days]=v
    catalog=[]
    for r in rows(root/'reports/game_metrics.csv'):
        uid=r['universe_id']
        catalog.append([r['name'],r['root_place_id'],r['genre'],float(r['avg_ccu_7d'] or 0),float(r['growth_7d']) if r['growth_7d'] else None,uid in winners,last.get(uid,[None]*14)])
    data=dict(day=day,stats=stats,tests=tests,ideas=ideas(games),games=catalog,eligible=len(games),risers=len(winners))
    db.close()
    if export:parquet(path)
    html=(BASE/'dashboard.in').read_text(encoding='utf8').replace('__DATA__',json.dumps(data).replace('<',r'\u003c'))
    from patterns import render
    from tracker2 import IDEAS as prototypes
    panel=render(games,confirmed,prototypes)
    html=html.replace('Tracker 2.3','Tracker 2.4').replace('TRACKER <span>2.3','TRACKER <span>2.4')
    html=html.replace('</nav>','<button>Mechanic trends</button></nav>',1)
    html=html.replace('<footer id="foot">',panel+'<footer id="foot">',1)
    tmp=out/'pending.html'
    tmp.write_text(html,encoding='utf8')
    tmp.replace(out/'Tracker2.html')
    (out/'ideas.json').write_text(json.dumps(data['ideas'],indent=2),encoding='utf8')
    print(day,stats,tests,len(catalog),len(games),len(winners),len(data['ideas']),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo',type=Path)
    p.add_argument('--out',type=Path,default=BASE/'dashboard')
    p.add_argument('--parquet',action='store_true')
    p.add_argument('--sync',action='store_true',help='Fast-forward a dedicated collector checkout every 30 minutes')
    a=p.parse_args()
    while True:
        if a.sync:subprocess.run(['git','-C',str(a.repo),'pull','--ff-only'],check=True)
        build(a.repo,a.out,a.parquet)
        if not a.sync:break
        time.sleep(1800)
