from unittest.mock import patch

from model_advisor import advise


def test_known_install_gate_uses_verified_local_rule_even_with_model_enabled():
    evidence = {"E1_target_sdk": 17, "E2_device_api": 36,
                "E5_install": "INSTALL_FAILED_DEPRECATED_SDK_VERSION"}
    with patch("model_advisor.get_config", side_effect=AssertionError("model should not be consulted")):
        result = advise(evidence, ["try-installation-floor-repair", "report-limit"],
                        "try-installation-floor-repair")
    assert result["action"] == "try-installation-floor-repair"
    assert result["model_status"] == "deterministic-install-gate"


def test_other_install_failures_remain_model_decisions():
    evidence = {"E1_target_sdk": 17, "E2_device_api": 36,
                "E5_install": "INSTALL_FAILED_NO_MATCHING_ABIS"}
    chosen = {"source": "model-tools", "action": "report-limit", "reason": "ABI mismatch"}
    with patch("model_advisor.get_config", return_value={"enabled": True}), \
         patch("model_advisor.run_agent", return_value=chosen) as agent:
        assert advise(evidence, ["try-installation-floor-repair", "report-limit"],
                      "try-installation-floor-repair") == chosen
    agent.assert_called_once()
