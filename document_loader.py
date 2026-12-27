import re
from pathlib import Path


def load_policy_chunks(file_path: str) -> list[dict]:

    text = Path(file_path).read_text(encoding="utf-8")

    sections = re.split(r"(?=^POL-\d{3}:)", text, flags=re.MULTILINE)

    chunks = []

    for section in sections:
        section = section.strip()

        if not section.startswith("POL-"):
            continue

        policy_id = section.split(":", 1)[0]

        sku_match = re.search(r"\((PRD-\d{3})\)", section)

        chunks.append({
           "id": policy_id,
           "source": Path(file_path).name,
           "text": section,
            "sku": sku_match.group(1) if sku_match else None,
        })

    return chunks