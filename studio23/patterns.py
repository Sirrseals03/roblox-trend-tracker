"""Descriptive mechanic signals from tagged games. No probabilities or training."""
from collections import defaultdict
from html import escape
from itertools import combinations
from statistics import median
from urllib.parse import quote


def analyze(games, confirmed):
    groups = defaultdict(dict)
    tagged = 0
    for g in sorted(games, key=lambda x: int(x['id'])):
        tags = sorted(set(filter(None, g['mechanics'])))
        if not tags:
            continue
        tagged += 1
        for key in [()] + [(t,) for t in tags] + list(combinations(tags, 2)):
            groups[key].setdefault(g['creator'], g)
    ref = groups.pop((), {})
    wins = {g['id'] for g in games if confirmed(g)}
    base = sum(g['id'] in wins for g in ref.values()) / max(len(ref), 1)
    rows = []
    for key, accounts in groups.items():
        n = len(accounts)
        if n < 5:
            continue
        hits = sorted((g for g in accounts.values() if g['id'] in wins),
                      key=lambda g: -g['growth'])
        growth = median(g['growth'] for g in accounts.values())
        floor = max(0, len(hits)-1)/(n-1)
        signal = len(hits) >= 3 and floor > base and growth > 0
        rows.append(dict(key=key, n=n, hits=hits, growth=growth, floor=floor, signal=signal))
    rows.sort(key=lambda r: (not r['signal'], -r['floor'], -r['growth'], r['key']))
    return tagged, len(ref), base, rows


def render(games, confirmed, ideas):
    tagged, size, base, rows = analyze(games, confirmed)
    parts = [f"""<section hidden><h1>Mechanic trends</h1>
<p>{tagged:,} of {len(games):,} games have mechanic tags. Across {size:,} creators, {base:.1%} of representative games were consistent risers. Games are at most 120 days old and averaged 50–5,000 players in both weeks.</p>
<p>Each creator gets one vote per row, using their lowest universe ID. A riser grew at least 15%, rose on at least three days and beat the prior week on a majority of at least five matched days. Sparse daily readings can distort these comparisons.</p>"""]
    leads = [r for r in rows if r['signal']]
    parts.append('<h2>Prototype tests</h2><div class="grid">')
    for r in leads[:6]:
        label = ' + '.join(t.replace('_',' ') for t in r['key'])
        links = ' · '.join('<a href="https://www.roblox.com/games/'+quote(str(g['place']),safe='')+'">'+escape(g['name'])+'</a>' for g in r['hits'][:3])
        pitch = next(((p,limit) for _,tag,p,limit in ideas.values() if tag and tag in r['key']),None)
        if r['key'] == ('clicker','fight_battle'):
            pitch = ('Beat the Bell • Tap in rhythm to charge a wind-up toy. Bank the charge or risk one more beat to push a rival toy out of the circle.',
                     'One ring, one scripted rival, three tempos. Test whether players retry after losing a streak.')
        prompt = ('<p>'+escape(pitch[0])+'</p><small>'+escape(pitch[1])+'</small>' if pitch else '')
        parts.append(f"""<article class="card"><small>{len(r['hits'])} risers / {r['n']} creators</small>
<h3>{escape(label.title())}</h3><b>{r['growth']:+.1%} median weekly growth</b>
<p>Inspect the loop in {links}</p>{prompt}</article>""")
    if not leads:
        parts.append('<p>No pattern cleared all three checks this week.</p>')
    parts.append("""</div><p>Highlights require positive median growth, three or more rising creators and a riser share above baseline even after removing one winner. Prototypes are hand-written tests of a matching mechanic. Tags are inferred and gameplay needs verification.</p>""")
    for length, title in [(1,'Single mechanics'), (2,'Mechanics seen together')]:
        parts.append(f"""<h2>{title}</h2><p>Creator share measures competition in this tagged sample. Low share alone cannot establish unmet demand. Groups below five creators are omitted.</p>
<div class="scroll"><table><thead><tr><th>Mechanic</th><th>Creators</th><th>Creator share</th><th>Risers</th><th>Without one winner</th><th>Median growth</th></tr></thead><tbody>""")
        for r in rows:
            if len(r['key']) != length:
                continue
            label = escape(' + '.join(t.replace('_',' ') for t in r['key']).title())
            parts.append(f"""<tr><td>{label}</td><td>{r['n']}</td><td>{r['n']/size:.1%}</td>
<td>{len(r['hits'])}/{r['n']}</td><td>{r['floor']:.1%}</td><td>{r['growth']:+.1%}</td></tr>""")
        parts.append('</tbody></table></div>')
    return ''.join(parts) + '</section>'
