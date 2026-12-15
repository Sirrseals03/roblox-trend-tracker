"""Read-only opportunity scanner for a Roblox Trend Tracker checkout."""
import argparse, csv, re, statistics, json
from pathlib import Path
from collections import Counter
from datetime import date, timedelta

# A prototype is one room/course, one repeatable interaction and a score.
# Phrase, optional V1 mechanic (audit only), prototype, scope boundary
IDEAS = {
 'Ragdoll physics': ('ragdolls?', '', 'Parcel Panic • Launch a floppy courier down a sorting belt. Time one bounce to land in the requested bin. Score consecutive deliveries.', 'One belt, three bins, one rig. Test landing consistency before adding multiplayer.'),
 'Obstacle course': ('obby|obbies','obby_climb','Switchback • Flip the solid color of a short obstacle course at each jump. Beat your previous time.', 'One course, two platform types, local timer.'),
 'Drifting': ('drift(?:ing)?','race_drive','Chalk Circle • Trace a changing chalk line with a sliding cart to keep a combo alive.', 'One lot and one cart. Skip open-world driving.'),
 'Fishing': ('fish(?:ing)?','fishing','Pocket Pier • Cast at moving shadows and match the rhythm of each bite.', 'One pier, three bite patterns, no trading.'),
 'Merge puzzle': ('merge|merging','merge','Lost Luggage • Merge matching bags to clear a conveyor before the next flight.', 'One grid and five bag tiers.'),
 'Short shifts': ('shift|cashier|janitor','job_shift','Night Returns • Catch inconsistent receipts before the queue fills.', 'One counter, three rules, no NPC pathfinding.'),
 'Click timing': ('clicker|per click','clicker','Bell Tower • Tap on the beat to ring a bell and keep a multiplier alive.', 'One timing bar and three tempos.'),
 'Mini trials': ('minigames?|mini games?', 'party_minigames','Floor Inspector • Memorize the safe tiles before the lights switch off and race across.', 'One grid, seeded patterns, one round timer.'),
 'Mining': ('mine|mining|dig|digging','break_mine','Echo Quarry • Follow audio and visual hints to uncover a buried crystal in six digs.', 'One resettable grid. Skip procedural caves.'),
 'Growing': ('farm|farming|garden|grow','grow_farm','Windowsill • Rotate three planters to catch moving sunlight before sunset.', 'One shelf and one crop.'),
 'Dress up': ('dress|outfit|fashion','dress_style','Color Call • Match a surprise palette with a small wardrobe before the timer ends.', 'One mannequin and recolors. No catalog or voting.'),
 'Survival': ('survive|survival','survive_nights','Last Light • Move a charging lamp between three stations during a blackout.', 'One room and one resource. Skip enemy AI.'),
 'Guessing': ('guess|quiz','quiz_guess','Shadow Queue • Identify rotating props from their silhouettes before the reveal.', 'One stage and ten props.'),
 'Shop': ('shop|store|supermarket','sell_shop','Shelf Sprint • Restock the flashing shelf before the next order arrives.', 'Three shelves and one order queue.'),
}
def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        yield from csv.DictReader(f)

def prepare(root,day):
    tags={r['universe_id']:r['mechanics'] for r in rows(root/'data/insights.csv')}
    creators={r['universe_id']:r.get('creator') or r['creator_type']+r['creator_id']
              for r in rows(root/'creators.csv' if (root/'creators.csv').exists() else root/'data/games.csv')}
    d=date.fromisoformat(day)-timedelta(days=1)
    p=root/'rolimons.csv' if (root/'rolimons.csv').exists() else root/f'data/third_party/rolimons/{d:%Y/%m}/{d}.csv'
    ro={r['universe_id']:r['playing'] for r in rows(p)} if p.exists() else {}
    result={}
    for r in rows(root/'reports/game_metrics.csv'):
        uid=r['universe_id']
        if not r['growth_7d'] or not 0<float(r['age_days'] or 0)<=120: continue
        if not all(50<=float(r[k] or 0)<=5000 for k in ('avg_ccu_7d','avg_ccu_prev_7d')): continue
        if not creators.get(uid,'').strip() or creators[uid] in ('Group0','User0'): continue
        result[uid]=dict(id=uid,name=r['name'],place=r['root_place_id'],creator=creators[uid],
            growth=float(r['growth_7d']),days=int(r['days_rising'] or 0),avg=float(r['avg_ccu_7d']),
            mechanics=tags.get(uid,'').split('|'),rolimons=ro.get(uid))
    return list(result.values())

def rising(g):
    return g['growth']>=.15 and g['days']>=3

def scan(games):
    baseline=sum(map(rising,games))/max(1,len(games))
    out=[]
    for label,(pattern,tag,pitch,limit) in IDEAS.items():
        matched=[g for g in games if re.search(r'\b(?:'+pattern+r')\b',re.sub(r'\[[^]]*\]','',g['name']),re.I)]
        # Choose one title per creator by stable ID, independent of growth.
        cohort=list({g['creator']:g for g in sorted(matched,key=lambda g:int(g['id']),reverse=True)}.values())
        wins=sorted(filter(rising,cohort),key=lambda g:-g['growth'])
        n=len(cohort)
        if n<5 or len(wins)<3: continue
        median=statistics.median(g['growth'] for g in cohort)
        floor=(len(wins)-1)/(n-1)
        if floor<=baseline or median<=statistics.median(g['growth'] for g in games): continue
        out.append(dict(label=label,count=n,wins=wins,median=median,adjusted=(len(wins)+10*baseline)/(n+10),
                        floor=floor,pitch=pitch,limit=limit,tag_only=sum(tag in g['mechanics'] and g not in matched for g in games) if tag else None))
    return baseline, sorted(out,key=lambda r:-r['adjusted'])

def report(games,day):
    base,results=scan(games)
    lines=['# Tracker 2.0  /  Solo prototype watchlist',day,
      f'{len(games):,} eligible games • {sum(map(rising,games))} risers ({base:.1%}) • {len(IDEAS)} concepts screened',
      'A riser grew at least 15% week over week with at least three rising days. A title match suggests a theme. Verify gameplay before building.']
    for r in results:
        wins=r['wins']
        lines.extend([f"## {r['label']}  /  {len(wins)} of {r['count']} creator accounts",
          f"Median weekly change {r['median']:+.1%}. After removing one winner, {r['floor']:.1%} still qualify. Adjusted riser rate {r['adjusted']:.1%}.",
          r['pitch'],r['limit'],
          'Supporting titles • weekly growth • weekly average CCU • last available prior-day Rolimons CCU'])
        for g in wins:
            name=re.sub(r'[\[\]<>]','',g['name'])
            lines.append(f"- [{name}](https://www.roblox.com/games/{g['place']}) • {g['growth']:+.1%} • {g['avg']:,.0f} • {g['rolimons'] or 'unavailable'}")
        if r['tag_only'] is not None: lines.append(f"Excluded {r['tag_only']} additional mechanic tags without title evidence.")
    if not results: lines.append('No signal cleared the filters.')
    lines.append('These are exploratory leads. A negative median means the typical game declined. Rolimons is a spot check only. Sparse sampling can miss peaks. No breakout probability is estimated.')
    return '\n\n'.join(lines)+'\n'

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--repo',type=Path)
    args=parser.parse_args()
    if args.repo:
        day=json.loads((args.repo/'reports/trends.json').read_text())['as_of'][:10]
        games=prepare(args.repo,day)
    else:
        day,games=json.loads((Path(__file__).parent/'sample/cohort.json').read_text(encoding='utf8'))
    print(report(games,day),end='')
