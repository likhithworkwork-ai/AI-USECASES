# utils/json_parser.py

import json
import re

def parse_json(text: str):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Attempt to extract JSON block
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except:
                pass

    raise ValueError(f"Invalid JSON response:\n{text}")