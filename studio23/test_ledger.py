import unittest,tempfile
from studio23.ledger import issue,grade,outcome,append,HORIZONS
from datetime import datetime,timezone,timedelta
class LedgerTests(unittest.TestCase):
    def test_closed(self):
        with self.assertRaises(ValueError):
            issue('',1,'fixture',7,.5,[1,2,3],list('abcde'),{'ready':False})
    def test_window(self):
        self.assertTrue(outcome([None]+[(200,40)]*7))
        self.assertIsNone(outcome([None]+[(200,40)]*6))
        self.assertFalse(outcome([(199,48)]*14))
    def test_immutable(self):
        with tempfile.TemporaryDirectory() as d:
            for h in HORIZONS:
                event=issue(d,1,'fixture',h,.5,[1,2,3],list('abcde'),
                    {'ready':True,'days':[{'day':str(datetime.now(timezone.utc).date()-timedelta(days=i)), 'slots':40} for i in range(7,-1,-1)]})
                with self.assertRaises(FileExistsError):append(d,event)
                with self.assertRaises(ValueError):grade(d,event['id'],{})

    def test_ready_flag_alone_is_insufficient(self):
        with self.assertRaises(ValueError):
            issue('',1,'fixture',7,.5,[1,2,3],list('abcde'),
                  {'ready':True,'days':[{'day':str(datetime.now(timezone.utc).date())}]})

    def test_same_slot_and_partial(self):
        from studio23.observations import summarize
        active={str(i) for i in range(1,11)}
        base=dict.fromkeys(active,200)
        polls={'2026-12-15T00:28:00Z':dict.fromkeys(active,999),
               '2026-12-15T00:01:00Z':base,
               '2026-12-15T00:30:00Z':dict.fromkeys(active-{'1','2'}|{'11','12'},0)}
        counts,daily=summarize(polls,active)
        self.assertEqual(counts[max(counts)],8)
        self.assertEqual(daily['1'],(200,1))
        self.assertEqual(daily['3'],(200,1))

    def test_per_game_missing(self):
        from studio23.observations import summarize
        active={str(i) for i in range(1,11)}
        polls={f'2026-12-15T{i//2:02}:{i%2*30:02}:00Z':
               dict.fromkeys(active if i else active-{'1'},200) for i in range(40)}
        _,daily=summarize(polls,active)
        self.assertIsNone(outcome([daily['1']]*7))
        self.assertTrue(outcome([daily['2']]*7))

    def test_gzip_conflicts_and_zero(self):
        import gzip
        from pathlib import Path
        from unittest.mock import patch
        from studio23.observations import read_day,st
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'day.csv'
            with gzip.open(str(path)+'.gz','wt') as f:
                f.write('ts,universe_id,playing\n')
                for v in ['1,0','2,345','2,200','3,-1','4,','5,12']:
                    f.write('2026-12-15T00:00:00Z,'+v+'\n')
                f.write('2026-12-15T25:00:00Z,6,10\n')
            with patch.object(st,'day_path',return_value=path):
                self.assertEqual(read_day('2026-12-15'),{'2026-12-15T00:00:00Z':{'1':0,'5':12}})
