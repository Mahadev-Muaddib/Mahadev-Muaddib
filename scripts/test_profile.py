"""Check calendar boundaries and repository data used by the profile."""
import unittest

from profile import metrics, project_section


class ProfileTests(unittest.TestCase):
    def sample(self, days):
        return {"days": days, "repos": []}

    def test_streaks_do_not_bridge_missing_or_inactive_days(self):
        stats = metrics(self.sample({"2026-01-01": 1, "2026-01-02": 4,
                                     "2026-01-04": 2, "2026-01-05": 0,
                                     "2026-01-06": 1}))
        self.assertEqual(stats["longest"], 2)
        self.assertEqual(stats["active"], 4)
        self.assertEqual(stats["weeks"][-1], 4)

    def test_week_blocks_do_not_double_count_boundaries(self):
        stats = metrics(self.sample({"2026-01-01": 1, "2026-01-07": 2,
                                     "2026-01-08": 3}))
        self.assertEqual(stats["weeks"][-2:], [1, 2])
        self.assertEqual(sum(stats["weeks"]), 3)

    def test_empty_activity_and_unclassified_repositories(self):
        data = self.sample({"2026-01-01": 0})
        data["repos"] = [{"fork": False, "language": None, "stargazers_count": 2},
                         {"fork": True, "language": "Python", "stargazers_count": 50}]
        stats = metrics(data)
        self.assertEqual(stats["longest"], 0)
        self.assertEqual(stats["busiest"], "NO ACTIVITY")
        self.assertEqual(stats["stars"], 2)
        self.assertEqual(stats["languages"], {})

    def test_project_descriptions_are_escaped(self):
        data = {"repos": [{"name": "demo", "description": '<script> & text',
                           "html_url": "https://github.com/example/demo", "language": None,
                           "fork": False, "archived": False, "stargazers_count": 0,
                           "forks_count": 0, "pushed_at": "2026-01-01T00:00:00Z"}]}
        section = project_section(data)
        self.assertNotIn("<script>", section)
        self.assertIn("&lt;script&gt; &amp; text", section)
        self.assertIn("Mixed", section)


if __name__ == "__main__":
    unittest.main()
