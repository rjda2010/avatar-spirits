"""Arena records are separate from the campaign and from other rule sets."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from engine import echo_mode
from engine.game import Game
from player import storage
from world.echo import EchoTrial


class RecordTests(TestCase):
    def setUp(self):
        self.game = Game.__new__(Game)
        self.game.sim = EchoTrial('earth')
        self.game.echo_scores = {}
        self.game.smoke = False

    def test_trial_never_writes_character_or_world(self):
        with patch.object(storage, 'write', side_effect=AssertionError('unexpected save')):
            for phase in ('intro','fight','choice','lost','won'):
                self.game.sim.phase = phase
                self.assertTrue(self.game.save())

    def test_scores_are_scoped_and_faster_ties_win(self):
        g = self.game
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'echo_records.json'
            with patch.object(echo_mode,'RECORDS', path):
                g.sim.phase = 'won'
                for score,sec,expected in [(3400,60,True),(3200,50,False),(3400,62,False),(3400,56,True)]:
                    g.sim.score,g.sim.time = score,sec
                    echo_mode.finish(g)
                    self.assertEqual(g.echo_best,expected)
                g.sim.difficulty = 'expert'
                g.sim.score = 3200
                echo_mode.finish(g)
                scores = storage.load(path,echo_mode.validate_records,'records')
                self.assertEqual(scores,{'earth_normal':[3400,56000],'earth_expert':[3200,56000]})
                path.write_bytes(b'{')
                self.assertEqual(storage.load(path,echo_mode.validate_records,'records'),
                                 {'earth_normal':[3400,56000]})

    def test_invalid_records_are_rejected(self):
        for scores in [None,{'earth_normal':[True,3500]}, {'fire_normal':[-1,0]},
                       {'air_expert':[1]}, {'water_nonsense':[250,3100]}]:
            with self.assertRaises(ValueError):
                echo_mode.validate_records(scores)
