import unittest

from tools.mercenary_engine import build_mercenary_proxy

# Rows captured from a community mercenary tool (intel.warera.wiki available-mercs, 2026-12-04):
# the top scorers plus the holders of the maximum damageLeft and reputation, so normalising over
# this subset equals normalising over the tool's full list. The tool's own `score` is the target.
COMMUNITY_ROWS = [
 {
  "name": "SAW-FORCES",
  "damageLeft": 20540787.854976278,
  "reputation": 36.76511686516056,
  "score": 0.8851426653953973
 },
 {
  "name": "Merryweather",
  "damageLeft": 9852990.443557365,
  "reputation": 134.0884767847043,
  "score": 0.6730296331687802
 },
 {
  "name": "Bountypon",
  "damageLeft": 6854140.65520047,
  "reputation": 76.43413538184828,
  "score": 0.541735193790149
 },
 {
  "name": "Legio Sancti Petri",
  "damageLeft": 6269094.559661041,
  "reputation": 92.19955701268094,
  "score": 0.5391971682653497
 },
 {
  "name": "BFB",
  "damageLeft": 7082101.1394956205,
  "reputation": 63.763494254455125,
  "score": 0.5343632566049409
 },
 {
  "name": "SPECTRE",
  "damageLeft": 2966037.900494585,
  "reputation": 162.06222259765602,
  "score": 0.48663848499197726
 }
]


def _data(mus, members, auctions=None):
    return {"mus": mus, "mu_members": members, "merc_auctions": auctions}


class MercenaryEngineTests(unittest.TestCase):
    def test_math_matches_community_score_when_given_damage_left(self):
        # Feeding damageLeft as the damage input must reproduce the community score exactly;
        # this proves weights and the log1p reputation term, not that the proxy input is equivalent.
        mus = [{"_id": r["name"], "name": r["name"], "mercenaryReputation": r["reputation"]} for r in COMMUNITY_ROWS]
        members = {r["name"]: {"weekly_damages_count": r["damageLeft"], "members_observed": 1,
                               "active_members_week": 1, "partial": False} for r in COMMUNITY_ROWS}
        result = build_mercenary_proxy(_data(mus, members), now=1)
        by_name = {i["name"]: i["score"] for i in result["items"]}
        for row in COMMUNITY_ROWS:
            self.assertAlmostEqual(by_name[row["name"]], row["score"], places=5, msg=row["name"])

    def test_result_is_labelled_proxy(self):
        result = build_mercenary_proxy(_data([], {}))
        self.assertFalse(result["is_community_score"])
        self.assertEqual(result["status"], "NO_DATA")
        self.assertTrue(any("damageLeft" in x for x in result["limitations"]))

    def test_mu_without_member_counters_is_not_ranked_or_zero_filled(self):
        mus = [{"_id": "a", "name": "A", "mercenaryReputation": 10}, {"_id": "b", "name": "B", "mercenaryReputation": 50}]
        members = {"a": {"weekly_damages_count": 100, "members_observed": 3, "active_members_week": 2, "partial": False}}
        result = build_mercenary_proxy(_data(mus, members), member_limit=30)
        self.assertEqual([i["id"] for i in result["items"]], ["a"])
        self.assertEqual(result["coverage"]["mus_analyzed"], 1)
        self.assertEqual(result["coverage"]["mus_with_reputation"], 2)

    def test_invalid_values_are_ignored(self):
        mus = [{"_id": "a", "mercenaryReputation": float("nan")}, {"_id": "b", "mercenaryReputation": -5},
               {"_id": "c", "mercenaryReputation": True}, {"_id": "d", "mercenaryReputation": 7}, None, "x"]
        members = {k: {"weekly_damages_count": 5} for k in "abcd"}
        members["d"]["weekly_damages_count"] = float("inf")
        self.assertEqual(build_mercenary_proxy(_data(mus, members))["status"], "NO_DATA")

    def test_single_candidate_and_zero_damage_do_not_divide_by_zero(self):
        mus = [{"_id": "a", "name": "A", "mercenaryReputation": 0.0}]
        members = {"a": {"weekly_damages_count": 0}}
        result = build_mercenary_proxy(_data(mus, members))
        self.assertEqual(result["items"][0]["score"], 0.0)

    def test_truncation_flag_and_auction_count(self):
        mus = [{"_id": str(i), "name": str(i), "mercenaryReputation": i + 1} for i in range(5)]
        members = {"4": {"weekly_damages_count": 9, "members_observed": 1, "active_members_week": 1, "partial": True}}
        result = build_mercenary_proxy(_data(mus, members, [{"x": 1}, {"x": 2}]), member_limit=3)
        self.assertTrue(result["coverage"]["truncated_by_limit"])
        self.assertEqual(result["coverage"]["auction_rows_observed"], 2)
        self.assertTrue(result["items"][0]["member_list_partial"])

    def test_missing_inputs_do_not_raise(self):
        self.assertEqual(build_mercenary_proxy({})["status"], "NO_DATA")
        self.assertIsNone(build_mercenary_proxy({})["coverage"]["auction_rows_observed"])

    def test_ranking_order_and_ties_are_deterministic(self):
        mus = [{"_id": "b", "name": "B", "mercenaryReputation": 10}, {"_id": "a", "name": "A", "mercenaryReputation": 10}]
        members = {k: {"weekly_damages_count": 50} for k in "ab"}
        self.assertEqual([i["id"] for i in build_mercenary_proxy(_data(mus, members))["items"]], ["a", "b"])


if __name__ == "__main__":
    unittest.main()
