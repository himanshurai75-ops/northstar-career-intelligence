from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import httpx
from fastapi import HTTPException
from backend.northstar import sheets, cloud_inbox


class ProductionSync(TestCase):
    def send(self, codes, operation, wait=""):
        url = sheets.BASE + "/example:batchUpdate"
        replies = [httpx.Response(code, request=httpx.Request("POST", url),
                                  headers={"Retry-After":wait}, json={}) for code in codes]
        with patch.object(httpx, "post", side_effect=replies) as post, patch("time.sleep") as sleep:
            if codes[-1] == 200:
                sheets.post(url, json={"requests":[operation]})
            else:
                with self.assertRaises(HTTPException):
                    sheets.post(url, json={"requests":[operation]})
            self.assertEqual(post.call_count, len(codes))
            self.assertEqual(sleep.call_count, len(codes)-1)

    def test_bounded_retry(self):
        self.send([429, 503, 200], {"updateCells":{}}, "2")
        self.send([503]*3, {"updateCells":{}})
        self.send([429], {"updateCells":{}}, "60")
        self.send([403], {"updateCells":{}})

    def test_do_not_duplicate(self):
        for name in ["appendCells", "addSheet", "deleteSheet"]:
            self.send([503], {name:{}})

    def test_retention_is_scoped(self):
        with TemporaryDirectory() as folder, patch.object(cloud_inbox,"ALERTS",Path(folder)):
            path=Path(folder)/"sample.bin"
            cache=Path(folder)/"sample"/"cloud.cache"
            cloud_inbox.store(path,"one",dict(items=[],agentLog={"events":[]}))
            cloud_inbox.store(path,"one",dict(items=[]))
            self.assertIn("agentLog",cloud_inbox.load(cache))
            cloud_inbox.store(path,"two",dict(items=[]))
            self.assertNotIn("agentLog",cloud_inbox.load(cache))
