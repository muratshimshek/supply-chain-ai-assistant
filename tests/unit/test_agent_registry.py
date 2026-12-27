from agent_registry import AgentRegistry


def expect_rejection(registry, agent_id, version=None):
    try:
        registry.resolve_agent(agent_id, version)
    except ValueError as error:
        print(f"PASS: {error}")
    else:
        raise AssertionError("Invalid configuration was accepted")


def main():
    registry = AgentRegistry()
    agent_id = "supply-chain-assistant"

    config = registry.resolve_agent(agent_id)

    assert config["version"] == "1.0.0"
    print("PASS: Default version resolved")

    config = registry.resolve_agent(agent_id, "1.0.0")

    assert config["version"] == "1.0.0"
    print("PASS: Explicit version resolved")

    assert config["model_id"] == "amazon.nova-lite-v1:0"
    print("PASS: Model configuration verified")

    assert "analyze_stock" in config["allowed_tools"]
    assert "approve_report" not in config["allowed_tools"]
    print("PASS: Tool configuration verified")

    expect_rejection(registry, agent_id, "0.9.0")
    expect_rejection(registry, agent_id, "9.0.0")
    expect_rejection(registry, "unknown-agent")

    registry.registry["agents"][0]["versions"][0]["status"] = "inactive"

    expect_rejection(registry, agent_id, "1.0.0")

    assert registry.parse_version("1.10.0") > registry.parse_version("1.2.0")
    print("PASS: Numeric version comparison")

    print("\nALL AGENT REGISTRY TESTS PASSED")


if __name__ == "__main__":
    main()