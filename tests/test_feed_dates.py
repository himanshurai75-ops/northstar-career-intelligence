import unittest
from datetime import timezone
from pydantic import ValidationError
from backend.northstar.leads import Lead


class FeedDates(unittest.TestCase):
    def test_browser_timestamp(self):
        data = dict(profile_key='test', url='https://www.linkedin.com/posts/sample-share-1234567890123456789/', evidence='Hiring a hospital operations manager')
        stamp = Lead(**data, published_at='2026-12-29T05:00:00.000Z').published_at
        self.assertEqual(stamp.tzinfo, timezone.utc)
        self.assertEqual(stamp, Lead(**data, published_at='2026-12-29T10:30:00+05:30').published_at)
        for value in ('2026-12-29T05:00:00', 'bad', 12345, '2026-13-40T00:00:00Z'):
            with self.assertRaises(ValidationError):
                Lead(**data, published_at=value)
        with self.assertRaises(ValidationError):
            Lead(**data, extra_field=True)
