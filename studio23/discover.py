"""Discover recurring language in eligible games, independently of preset ideas."""
import argparse
import json
import re
from collections import defaultdict
from datetime import date,timedelta
from pathlib import Path
from statistics import median
from tracker2 import prepare, rising, rows

NOISE=set('the and for with from this that all your our you are into out can new upd update beta alpha early access free vip release test testing event limited game games simulator sim player players online multiplayer christmas winter halloween halloween part season one two'.split())

def phrases(name):
    clean=re.sub(r"\[[^]]*\]|\([^)]*\)",' ',name.casefold())
    found=set()
    for part in re.split(r'[^\w\s]+',clean):
        words=part.split()
        for i,w in enumerate(words):
            if len(w)<3 or not w.isalpha() or w in NOISE:
                continue
            found.add(w)
            for length in (2,3):
                chunk=words[i:i+length]
                if len(chunk)==length and chunk[-1] not in NOISE and all(t.isalpha() for t in chunk):
                    found.add(' '.join(chunk))
    return found

def history(root,day,games):
    index={g['id']:g for g in games}
    for g in games:
        g['history']=[None]*14
    for i in range(14):
        d=date.fromisoformat(day)-timedelta(days=14-i)
        file=root/f'data/rollups/{d:%Y/%m}/{d}.csv'
        if not file.exists():
            continue
        for r in rows(file):
            if r['universe_id'] in index and r['avg_ccu'] and int(r['samples'])>0:
                index[r['universe_id']]['history'][i]=[float(r['avg_ccu']),int(r['samples'])]

def paired(g):
    h=g['history']
    comparisons=[b[0]>a[0] for a,b in zip(h[:7],h[7:]) if a and b and a[1] and b[1]]
    return sum(comparisons),len(comparisons)

def confirmed(g):
    up,n=paired(g)
    return rising(g) and n>=5 and up>n/2

def discover(games):
    # Stable representative per account within each phrase, including the reference population.
    groups=defaultdict(dict)
    for g in sorted(games,key=lambda g:int(g['id']),reverse=True):
        for word in phrases(g['name'])|{''}:
            groups[word][g['creator']]=g
    ref=list(groups.pop('',{}).values())
    base=sum(map(confirmed,ref))/max(1,len(ref))
    tested=0
    leads=[]
    for term,accounts in sorted(groups.items()):
        group=list(accounts.values())
        n=len(group)
        if n<3: continue
        tested+=1
        wins=sorted(filter(confirmed,group),key=lambda g:-g['growth'])
        k=len(wins)
        if k<2 or (k-1)/(n-1)<=base: continue
        typical=median(g['growth'] for g in group)
        if typical<=0 and (n<5 or k<3 or typical<=median(g['growth'] for g in ref)): continue
        tier='Broader evidence' if n>=5 and k>=3 else 'Early watch'
        leads.append(dict(term=term,tier=tier,n=n,wins=wins,median=typical,
                          score=(k+10*base)/(n+10),after=(k-1)/(n-1)))
    leads.sort(key=lambda x:(x['tier'],-x['score'],-len(x['term'])))
    unique={}
    for lead in leads:
        key=tuple(sorted(g['id'] for g in lead['wins']))
        unique.setdefault(key,lead)
    return len(ref),base,tested,list(unique.values())

def render(day,games):
    total,base,tested,leads=discover(games)
    out=['# Automatic discovery • '+day,
         f'{len(games):,} games • {total:,} reference accounts • {base:.1%} reference riser rate • {tested} phrases with at least three accounts.',
         'Each riser grew at least 15% with three rising days and beat the previous week on a majority of at least five paired weekdays. Links show growth and weekdays won. Median includes losing titles.',
         'These are title patterns. Check actual gameplay and solo scope before building. Multiple searches, thin daily coverage and overlapping audiences can create false leads.']
    if not leads: out.append('No qualifying patterns. Check rollup coverage before drawing conclusions.')
    for x in leads:
        out.append(f"## {x['term'].title()} • {x['tier']}")
        out.append(f"{len(x['wins'])}/{x['n']} accounts rising • median {x['median']:+.1%} • {x['after']:.1%} rising after dropping the strongest riser")
        for g in x['wins']:
            up,n=paired(g)
            title=re.sub(r'[^\w +!-]','',re.sub(r'\[[^]]*\]','',g['name'])).strip()
            out.append(f"- [{title}](https://www.roblox.com/games/{g['place']}) • {g['growth']:+.1%} • {up}/{n} days")
    return '\n\n'.join(out)+'\n'

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--repo',type=Path)
    root=parser.parse_args().repo
    if root:
        day=json.loads((root/'reports/trends.json').read_text(encoding='utf8'))['as_of'][:10]
        games=prepare(root,day)
        history(root,day,games)
    else:
        day,games=json.loads((Path(__file__).parent/'sample/cohort.json').read_text(encoding='utf8'))
    print(render(day,games),end='')
