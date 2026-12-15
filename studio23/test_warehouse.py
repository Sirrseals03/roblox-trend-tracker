import unittest,tempfile,sqlite3
from warehouse import ingest,Path,evaluate
class WarehouseTests(unittest.TestCase):
 def test_reimport(self):
    with tempfile.TemporaryDirectory() as folder:
        r=Path(folder)
        (r/'reports').mkdir()
        (r/'reports/game_metrics.csv').write_text('universe_id,name,root_place_id,genre\n1,XYZ,2,Other\n')
        (r/'creators.csv').write_text('universe_id,creator\n1,Group1\n')
        p=r/'data/rollups/2026/01'
        p.mkdir(parents=True)
        db=sqlite3.connect(':memory:')
        for i in range(1,22):
            day='2026-01-%02d'%i
            v=100 if i<=7 else 200
            (p/(day+'.csv')).write_text(f'date,universe_id,samples,avg_ccu,peak_ccu\n{day},1,2,{v},{v}\n')
        for _ in range(2):ingest(r,db,'2026-01-22')
        self.assertEqual(db.execute('select count(*) from daily').fetchone()[0],21)
        self.assertEqual(evaluate(db,'2026-01-22'),[['2026-01-15',1,0,25]])
        db.close()
