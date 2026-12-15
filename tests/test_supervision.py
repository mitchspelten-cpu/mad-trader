import tempfile
import unittest
from pathlib import Path
from mad_trader.app.supervision import Control, Schedule, STOP, HALT, CHECK, exclusive
from mad_trader.execution.scenario import clock


class Supervision(unittest.TestCase):
    def test_schedule(self):
        plan = Schedule(limit=2)
        self.assertIn("evaluation",plan.due(clock(1)))
        self.assertFalse(plan.due(clock(1)))
        self.assertEqual(plan.due(clock(2),False),["health"])
        with self.assertRaises(ValueError):
            plan.due(clock(3))

    def test_recovery(self):
        path = Path(self.enterContext(tempfile.TemporaryDirectory()))
        control = Control(path)
        control.initialize()
        old = control.path.read_bytes()
        with exclusive(path),self.assertRaises(BlockingIOError),exclusive(path):
            self.fail()
        control.append("Monitoring","owner")
        control.append(STOP,"stop")
        with self.assertRaises(ValueError):
            control.append("Market closed","closed")
        control.append(HALT,"receipt")
        self.assertEqual(Control(path).status(),HALT)
        with self.assertRaises(ValueError):
            control.append("Monitoring","restart")
        control.path.write_bytes(old)
        self.assertEqual(control.status(),CHECK)
        control.witness.unlink()
        self.assertEqual(control.status(),CHECK)
