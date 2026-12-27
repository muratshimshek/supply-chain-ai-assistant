import os
import boto3


class BedrockClient:
    def __init__(
        self,
        region: str = "eu-north-1",
        model_id: str = "amazon.nova-lite-v1:0",
    ):
        self.model_id = model_id
        self.client = boto3.client(
            "bedrock-runtime",
            region_name=os.getenv("AWS_DEFAULT_REGION", region),
        )

    def converse(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        system_prompt: str | None = None,
    ) -> dict:
        request = {
            "modelId": self.model_id,
            "messages": messages,
            "inferenceConfig": {
                "maxTokens": 1024,
                "temperature": 0.1,
            },
        }

        if tools:
            request["toolConfig"] = {
                "tools": tools
            }

        if system_prompt:
            request["system"] = [
                {"text": system_prompt}
            ]
        return self.client.converse(**request)