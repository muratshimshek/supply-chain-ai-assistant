def main():
    from bedrock_client import BedrockClient


    client = BedrockClient()

    messages = [
        {
            "role": "user",
            "content": [
                {
                    "text": "A warehouse has 200 units and sold 240 over 30 days. How many days of coverage remain?"
                }
            ],
        }
    ]

    response = client.converse(messages)

    print("Response:")
    print(response["output"]["message"]["content"][0]["text"])

    print("\nToken usage:")
    print(response["usage"])

    print("\nMetrics:")
    print(response["metrics"])

    print("\nStop reason:")
    print(response["stopReason"])

if __name__ == "__main__":
    main()
