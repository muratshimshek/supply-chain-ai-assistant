def main():
    from opensearch_client import create_opensearch_client


    client = create_opensearch_client()

    info = client.info()
    health = client.cluster.health()

    print("Version:", info["version"]["number"])
    print("Cluster:", info["cluster_name"])
    print("Status:", health["status"])

    assert client.ping()
    assert health["status"] in ("green", "yellow")

    print("OpenSearch connection test passed.")

if __name__ == "__main__":
    main()
