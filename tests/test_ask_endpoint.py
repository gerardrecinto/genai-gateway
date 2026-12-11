from fastapi.testclient import TestClient

from genai_gateway.app import app

client = TestClient(app)


def test_ask_returns_answer_and_sources():
    r = client.post("/ask", json={"question": "How do I roll back a Kubernetes deployment?", "client_id": "t-ask-1"})
    assert r.status_code == 200
    body = r.json()
    assert "rollout undo" in body["answer"]
    assert body["sources"][0].startswith("kubernetes_rollback.md")
    assert body["prompt_version"] == "v2" and body["provider"] == "extractive"


def test_ask_rejects_unknown_prompt_version():
    r = client.post("/ask", json={"question": "x y z", "client_id": "t-ask-2", "prompt_version": "v9"})
    assert r.status_code == 422


def test_ask_redacts_identifiers_before_retrieval():
    r = client.post("/ask", json={"question": "My SSN is 123-45-6789, how do I release a Terraform lock?", "client_id": "t-ask-3"})
    assert r.status_code == 200
    assert "123-45-6789" not in r.text
