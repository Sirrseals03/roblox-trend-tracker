"""Generate only the static Tracker 2.3 page in the existing Pages artifact."""
from datetime import datetime,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from build import build
import json,os,sys

def publish(repo,site):
    with TemporaryDirectory() as tmp:
        out=Path(tmp)
        build(repo,out)
        s=(out/'Tracker2.html').read_text(encoding='utf8')
        payload=json.JSONDecoder().raw_decode(s.split('const d=',1)[1])[0]
        if not payload['games'] or not payload['stats'][3]:
            raise ValueError('Missing source data')
        stamp=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
        s=s.replace("Offline snapshot  /  ","Reports  /  ").replace('</footer>', '</footer><footer>Built '+stamp+' · <a href="../">Original dashboard</a></footer>')
        target=site/'tracker2'
        target.mkdir(parents=True,exist_ok=True)
        (target/'index.html').write_text(s,encoding='utf8')
        print('Tracker 2.3 published to artifact',stamp)

if __name__=='__main__':
    publish(Path(sys.argv[1]),Path(sys.argv[2]))
