import os
from secrets import compare_digest


def role(token):
    for name in ("viewer", "reviewer"):
        expected = os.getenv(name.upper() + "_TOKEN")
        if expected and token and compare_digest(token.encode(), expected.encode()):
            return name
    return None
