from datetime import datetime,timezone,timedelta
import unittest
from unittest.mock import patch
from studio23.pulse import health,success,valid,sample,st
NOW=datetime(2026,12,15,9,5,tzinfo=timezone.utc)
class PulseTests(unittest.TestCase):
    def test_gate(self):
        dates={}
        for i in range(1,8):
            day=str(NOW.date()-timedelta(days=i))
            dates[day]={day+f'T{j//2:02}:{j%2*30:02}:00Z':90 for j in range(40)}
        self.assertTrue(health(NOW,100,dates)['ready'])
        dates[day].popitem()
        self.assertFalse(health(NOW,100,dates)['ready'])
        del dates[str(NOW.date()-timedelta(days=1))]
        self.assertEqual(health(NOW,100,dates)['qualified_days'],0)
    def test_partial_and_duplicate(self):
        self.assertEqual(len(valid({'2026-12-15T09:01:00Z':100,'2026-12-15T09:05:00Z':90,'2026-12-15T09:40:00Z':89},100)),1)
    @patch.object(st,'append_rows')
    def test_retry(self,write):
        stamps={}
        with self.assertRaises(ValueError):sample(NOW,['1'],stamps,lambda ids:{'1':{}})
        write.assert_not_called()
        sample(NOW,['1'],stamps,lambda ids:{'1':{'playing':0}})
        self.assertEqual(sample(NOW,['1'],stamps,None),'already covered')
        write.assert_called_once()
    def test_seven(self):
        self.assertTrue(success([(200,40)]*7))
        self.assertFalse(success([(300,40)]*6+[(199,48)]))
        self.assertIsNone(success([(300,40)]*6+[None]))
        self.assertIsNone(success([(300,39)]*7))
