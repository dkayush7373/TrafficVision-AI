"""In-process HTTP checks using a temporary viewer key."""

import os
import secrets

from fastapi.testclient import TestClient

from api.main import app

if __name__ == "__main__":
    token = secrets.token_urlsafe()
    os.environ["VIEWER_TOKEN"] = token
    with TestClient(app) as client:
        denied = client.get("/counts").status_code
        client.headers["Authorization"] = "Bearer " + token
        read = client.get("/counts").status_code
        review = client.post("/violations/0/review?status=approved").status_code
        print(denied, read, review)
        assert (denied, read, review) == (401, 200, 403)
