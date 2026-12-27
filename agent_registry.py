import json
from pathlib import Path


class AgentRegistry:

    def __init__(self):
        registry_path = Path(__file__).resolve().parent / "agent_registry.json"

        with registry_path.open("r", encoding="utf-8") as file:
            self.registry = json.load(file)

    @staticmethod
    def parse_version(version: str) -> tuple[int, ...]:
        return tuple(int(part) for part in version.split("."))

    def resolve_agent(
        self,
        agent_id: str,
        version: str | None = None,
    ) -> dict:

        for agent in self.registry["agents"]:

            if agent["agent_id"] != agent_id:
                continue

            selected_version = version or agent["default_version"]

            if self.parse_version(selected_version) < self.parse_version(
                agent["minimum_supported_version"]
            ):
                raise ValueError("Agent version is no longer supported.")

            for configuration in agent["versions"]:

                if configuration["version"] != selected_version:
                    continue

                if configuration["status"] != "active":
                    raise ValueError("Agent version is not active.")

                return {
                    "agent_id": agent_id,
                    "name": agent["name"],
                    "version": selected_version,
                    "model_id": configuration["model_id"],
                    "allowed_tools": configuration["allowed_tools"],
                }

            raise ValueError("Agent version not found.")

        raise ValueError("Agent not found.")