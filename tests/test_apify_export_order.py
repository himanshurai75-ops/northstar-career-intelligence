from unittest import TestCase
from unittest.mock import patch
from backend.northstar.analytics import apify_table

class ExportOrder(TestCase):
    def test_captures_first_then_posted(self):
        items={
            1:dict(title='unknown',posted='2026-12-24'),
            2:dict(title='previous',captured='2026-12-23T10:00:00+05:30'),
            3:dict(title='older posting',captured='2026-12-23T05:00:00Z',posted='2026-12-20'),
            4:dict(title='newer posting',captured='2026-12-23T05:00:00Z',posted='2026-12-21')}
        with patch('backend.northstar.apify_search.lead_index',return_value=items):
            rows=apify_table('test')
        self.assertEqual([r[2] for r in rows[1:]],['newer posting','older posting','previous','unknown'])
