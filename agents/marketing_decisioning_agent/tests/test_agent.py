import json
import unittest

from app.agent import estimate_agent_fleet_finops, root_agent


class TestMarketingDecisioningAgent(unittest.TestCase):
    def test_agent_tools_registered(self) -> None:
        self.assertEqual(root_agent.name, "marketing_decisioning_agent")
        self.assertGreaterEqual(len(root_agent.tools), 8)

    def test_finops_estimator_savings(self) -> None:
        raw = json.loads(estimate_agent_fleet_finops(num_agents=25, daily_decisions_per_agent=80, context_cache_hit_rate=0.85))
        self.assertEqual(raw["fleet_scale"]["num_agents"], 25)
        self.assertGreater(raw["cost_reduction_achieved_pct"], 60.0)


if __name__ == "__main__":
    unittest.main()
