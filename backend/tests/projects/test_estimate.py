from planliste_factory import PROJECT_ID, planliste_bytes

from app.projects.template_sources import estimate_file, template_file


def test_estimate_is_fixed_and_independent_of_drawings(database, client):
    original = planliste_bytes()
    url = f"/api/projects/{PROJECT_ID}"
    endpoint = url + "/estimated-planliste"
    files = {"file": ("project.xlsx", original)}
    assert client.post(endpoint, json={"drawing_count": 5}).status_code == 404
    assert client.post("/api/projects/import/confirm", files=files).status_code == 201
    assert client.get(url).json()["estimated_drawing_count"] is None
    for invalid in (-1, 1.5, False, None, "20", 2**31):
        assert client.post(endpoint, json={"drawing_count": invalid}).status_code == 422
    assert not estimate_file(PROJECT_ID).exists()
    assert client.post(endpoint, json={"drawing_count": 5}).status_code == 201
    assert client.post(endpoint, json={"drawing_count": 6}).status_code == 409

    added = client.post(url + "/drawings", json={"drawing_code": "NEW"})
    assert added.status_code == 201
    for project in (client.get("/api/projects").json()[0], client.get(url).json()):
        assert project["estimated_drawing_count"] == 5
        assert (project["drawing_count"], project["submission_count"]) == (3, 2)
    assert client.delete(f"/api/drawings/{added.json()['drawing_id']}").status_code == 204
    project = client.get(url).json()
    assert (project["estimated_drawing_count"], project["drawing_count"]) == (5, 2)
    assert template_file(PROJECT_ID).read_bytes() == original

    assert client.delete(url).status_code == 204
    assert not estimate_file(PROJECT_ID).exists()
    assert client.post("/api/projects/import/confirm", files=files).status_code == 201
    assert client.post(endpoint, json={"drawing_count": 0}).status_code == 201
    assert client.get(url).json()["estimated_drawing_count"] == 0
    assert client.post(endpoint, json={"drawing_count": 1}).status_code == 409
