import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import probe_endpoints as probe


class ProbeEndpointsTests(unittest.TestCase):
    def test_describe_shape_keeps_types_not_values(self):
        shape = probe.describe_shape({"items": [{"user": "secret-id", "weeklyDamagesCount": 5}], "nextCursor": None})
        self.assertEqual(shape["items"]["item"]["weeklyDamagesCount"], "int")
        self.assertNotIn("secret-id", json.dumps(shape))
        self.assertEqual(shape["nextCursor"], "NoneType")

    def test_describe_shape_depth_limit_and_empty_list(self):
        self.assertEqual(probe.describe_shape([])["item"], None)
        deep = {"a": {"b": {"c": {"d": 1}}}}
        self.assertEqual(probe.describe_shape(deep, max_depth=2)["a"]["b"], {"type": "dict", "keys": ["c"]})

    def test_counter_summary(self):
        rows = [{"w": 10}, {"w": 0}, {"w": 30}, {"w": None}, {"w": True}, {"x": 1}]
        summary = probe.counter_summary(rows, "w")
        self.assertEqual((summary["rows"], summary["min"], summary["max"], summary["sum"], summary["positive"]),
                         (3, 0.0, 30.0, 40.0, 2))
        self.assertIsNone(probe.counter_summary(rows, "missing"))

    def test_first_working_tries_candidates_in_order(self):
        def fake(proc, inp):
            if inp == {"muId": "m"}:
                return {"items": []}
            raise RuntimeError("404")
        with mock.patch.object(probe, "call", side_effect=fake):
            data, used, attempts = probe.first_working("p", [{"id": "m"}, {"muId": "m"}, {"mu": "m"}])
        self.assertEqual(used, {"muId": "m"})
        self.assertEqual([a["ok"] for a in attempts], [False, True])

    def test_first_working_reports_all_failures(self):
        with mock.patch.object(probe, "call", side_effect=RuntimeError("boom")):
            data, used, attempts = probe.first_working("p", [{"a": 1}, {"b": 2}])
        self.assertIsNone(data)
        self.assertIsNone(used)
        self.assertEqual(len(attempts), 2)

    def test_main_writes_report_without_player_ids(self):
        def fake(proc, inp=None):
            if proc == "muMember.getByMu":
                return {"items": [{"user": "player-123", "weeklyDamagesCount": 7}, {"user": "player-456", "weeklyDamagesCount": 0}]}
            if proc == "mu.getById":
                return {"_id": "m1", "name": "X", "members": ["player-123"]}
            return {"items": [{"_id": "auction-9"}], "nextCursor": None}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(probe, "call", side_effect=fake), \
                mock.patch.object(probe, "DATA_DIR", Path(tmp)), mock.patch("sys.argv", ["probe", "m1"]), \
                mock.patch("builtins.print"):
            code = probe.main()
            text = (Path(tmp) / "probe_report.json").read_text(encoding="utf-8")
        report = json.loads(text)
        self.assertEqual(code, 0)
        self.assertEqual(report["muMember.getByMu"]["counters"]["weeklyDamagesCount"]["sum"], 7.0)
        self.assertNotIn("player-123", text)
        self.assertNotIn("auction-9", text)

    def test_main_exit_code_is_nonzero_when_an_endpoint_fails(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(probe, "call", side_effect=RuntimeError("x")), \
                mock.patch.object(probe, "DATA_DIR", Path(tmp)), mock.patch("sys.argv", ["probe", "m1"]), \
                mock.patch("builtins.print"):
            self.assertEqual(probe.main(), 1)

    def test_pick_mu_id_uses_highest_reputation(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "data.json").write_text(json.dumps({"mus": [
                {"_id": "low", "mercenaryReputation": 1}, {"_id": "high", "mercenaryReputation": 9}, {"_id": "none"}]}))
            with mock.patch.object(probe, "DATA_DIR", Path(tmp)), mock.patch("sys.argv", ["probe"]):
                self.assertEqual(probe.pick_mu_id(), "high")


if __name__ == "__main__":
    unittest.main()
