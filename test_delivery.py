import unittest
from datetime import date, datetime
from unittest.mock import Mock, patch

from delivery import BEIJING, SEND_STEP, delivered, due

DAY = date(2026, 12, 23)


class DeliveryTests(unittest.TestCase):
    def history(self, conclusion='success', event='schedule', completed='2026-12-23T00:25:00Z'):
        return Mock(side_effect=[
            [{'id': 42, 'event': event, 'run_attempt': 1}],
            [{'steps': [
                {'name': '部署网页', 'conclusion': 'success'},
                {'name': SEND_STEP, 'conclusion': conclusion, 'completed_at': completed},
            ]}],
        ])

    def test_schedule_and_manual_send_both_count(self):
        for event in ('schedule', 'workflow_dispatch'):
            self.assertTrue(delivered(DAY, self.history(event=event)))

    def test_no_successful_send(self):
        for result in ('skipped', 'failure', 'cancelled'):
            self.assertFalse(delivered(DAY, self.history(result)))
        self.assertFalse(delivered(DAY, self.history(event='push')))
        self.assertFalse(delivered(DAY, Mock(return_value=[])))

    def test_china_day_boundary(self):
        self.assertFalse(delivered(DAY, self.history(completed='2026-12-22T15:59:59Z')))
        self.assertTrue(delivered(DAY, self.history(completed='2026-12-22T16:00:00Z')))

    def test_delayed_cron_and_manual(self):
        check = Mock(return_value=False)
        early = datetime(2026, 12, 23, 8, 16, tzinfo=BEIJING)
        self.assertFalse(due(early, True, check))
        check.assert_not_called()
        self.assertTrue(due(early, False, check))
        self.assertTrue(due(early.replace(minute=17), True, check))
        check.return_value = True
        self.assertFalse(due(early.replace(hour=15), True, check))
        check.assert_called_with(DAY)

    @patch.dict('os.environ', GITHUB_RUN_ID='42')
    def test_reruns_check_earlier_attempt(self):
        self.assertFalse(delivered(DAY, self.history()))
        read = self.history()
        read.side_effect = [[{'id': 42,'event': 'schedule','run_attempt': 2}],
                            [{'steps': [{'name': SEND_STEP, 'conclusion': 'success',
                                         'completed_at': '2026-12-23T00:30:00Z'}]}]]
        self.assertTrue(delivered(DAY, read))

    def test_no_blind_retry_when_history_unavailable(self):
        with self.assertRaises(OSError):
            delivered(DAY, Mock(side_effect=OSError('unavailable')))
