import unittest
from unittest.mock import patch
from backend.northstar import discovery


class ScanRecovery(unittest.TestCase):
    def test_backoff(self):
        self.assertEqual([discovery.scan_interval(n) for n in range(6)],
                         [3600, 300, 600, 1200, 1800, 1800])

    def test_worker_retries_then_resumes_hourly(self):
        with patch.object(discovery.time, 'time', side_effect=[100,399,400,999,1000,4599,4600]), \
             patch.object(discovery.time, 'sleep', side_effect=[None]*6+[KeyboardInterrupt]), \
             patch.object(discovery, 'TRIGGER') as trigger, \
             patch.object(discovery, 'cycle', side_effect=[False,False,True,True]) as cycle, \
             patch('backend.northstar.alerts.ALERTS'), patch.object(discovery.logging,'warning'):
            trigger.exists.return_value=False
            with self.assertRaises(KeyboardInterrupt):
                discovery.worker()
            self.assertEqual(cycle.call_count,4)
