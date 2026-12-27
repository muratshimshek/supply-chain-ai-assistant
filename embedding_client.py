import json

import os
import boto3


class EmbeddingClient:

    def __init__(
        self,
        region: str = "eu-north-1",
        model_id: str = "amazon.titan-embed-text-v2:0",
    ):
        self.model_id = model_id

        self.client = boto3.client(
            "bedrock-runtime",
            region_name=os.getenv("AWS_DEFAULT_REGION", region),
        )

    def embed(self, text: str) -> list[float]:
        response = self.client.invoke_model(
            modelId=self.model_id,
            contentType="application/json",
            accept="application/json",
            body=json.dumps({
                "inputText": text,
                "dimensions": 512,
                "normalize": True,
            }),
        )

        result = json.loads(response["body"].read())

        return result["embedding"]