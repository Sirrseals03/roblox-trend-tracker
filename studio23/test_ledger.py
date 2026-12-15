import unittest,tempfile
from studio23.ledger import issue,grade,outcome,append,HORIZONS
from datetime import datetime,timezone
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
                    {'ready':True,'days':[{'day':str(datetime.now(timezone.utc).date())}]})
                with self.assertRaises(FileExistsError):append(d,event)
                with self.assertRaises(ValueError):grade(d,event['id'],{})
