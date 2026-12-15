import unittest
try:
    from studio23.patterns import analyze, render
except ImportError:
    from patterns import analyze, render


def sample():
    return [dict(id=str(i),creator=str(i),mechanics=['a','b','a'] if i<5 else ['c'],
                 growth=.2,place='1',name='<unsafe>') for i in range(20)]


def winner(g):
    return int(g['id'])<3


class PatternTests(unittest.TestCase):
    def test_creator_and_duplicate_tags(self):
        games=sample()
        games.append(dict(games[0],id='21'))
        tagged,size,base,rows=analyze(games,winner)
        self.assertEqual((tagged,size,base),(21,20,.15))
        pair=next(r for r in rows if len(r['key'])==2)
        self.assertEqual((pair['n'],pair['floor'],pair['signal']),(5,.5,True))

    def test_negative_median(self):
        games=sample()
        for g in games:
            g['growth']=-.1
        self.assertFalse(any(r['signal'] for r in analyze(games,winner)[3]))

    def test_empty_and_escape(self):
        self.assertIn('No pattern',render([],winner,{}))
        self.assertIn('&lt;unsafe&gt;',render(sample(),winner,{}))
