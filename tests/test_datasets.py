import io

from fastapi.testclient import TestClient
from openpyxl import Workbook

from floorcast.api import create_app

SAMPLE = b"Event ID,Timestamp,Origin Floor,To Floor,Passengers\na,2026-01-05T08:00+05:30,0,2,3\nb,2026-01-05T09:00,2,0,\n"


def upload(
    client, data=SAMPLE, filename="history.csv", token=None, timezone="Asia/Kolkata"
):
    return client.post(
        "/api/dataset-import",
        params={
            "source": "Lobby observations",
            "filename": filename,
            "timezone": timezone,
        },
        headers={"X-Import-Preview": token} if token else {},
        content=data,
    )


def test_preview_import_provenance_dedupe_archive_and_isolation(tmp_path):
    path = tmp_path / "data.sqlite"
    with TestClient(create_app(database=path)) as client:
        assert upload(client).status_code == 403
        client.get("/api/view")
        cookie = client.cookies.get("floorcast")
        proposed = upload(client).json()
        assert proposed["added"] == 2 and proposed["error_count"] == 0
        assert proposed["column_mapping"]["To Floor"] == "destination"
        assert proposed["rows"][0]["observed_at"] == "2026-01-05T02:30:00.000000Z"
        assert proposed["rows"][1]["count"] is None
        assert client.get("/api/datasets").json() == []
        assert (
            upload(client, SAMPLE + b"\n", token=proposed["token"]).status_code == 409
        )
        written = upload(client, token=proposed["token"]).json()
        assert written["version"] == 1 and written["added"] == 2
        dataset_id = written["id"]
        endpoint = f"/api/datasets/{dataset_id}"
        review = client.get(endpoint + "?floor=2&direction=down").json()
        assert len(review) == 1 and review[0]["row_number"] == 3
        assert review[0]["import_sha256"] == proposed["sha256"]
        assert "source_event_id" in client.get(endpoint + "?format=csv").text
        for file_format in ("csv", "json", "xlsx"):
            exported = client.get(endpoint + "?format=" + file_format)
            result = upload(
                client, exported.content, "round-trip." + file_format
            ).json()
            assert result["duplicates"] == 2 and result["error_count"] == 0

        duplicates = upload(client).json()
        assert duplicates["duplicates"] == 2 and duplicates["added"] == 0
        assert upload(client, token=duplicates["token"]).json()["version"] == 1
        assert upload(client, token=proposed["token"]).status_code == 409
        assert client.post(endpoint + "/archive").json()["archived"]
        assert upload(client).json()["added"] == 2
        assert len(client.get(endpoint).json()) == 2
        assert client.get("/api/view").json()["waiting"] == 1

    with TestClient(create_app(database=path)) as client:
        client.get("/api/view")
        assert client.get(endpoint).status_code == 404
        client.cookies.clear()
        client.cookies.set("floorcast", cookie)
        assert client.get("/api/datasets").json()[0]["archived_at"]
        provenance = client.get(endpoint + "/imports").json()[0]
        assert provenance["filename"] == "history.csv"
        assert provenance["timezone"] == "Asia/Kolkata"


def test_invalid_rows_conflicts_and_excel_json_formats():
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["Event ID", "Timestamp", "Floor", "Direction"])
    sheet.append(["x", "2026-01-05T08:00+00:00", 0, "up"])
    stream = io.BytesIO()
    workbook.save(stream)
    with TestClient(create_app()) as client:
        client.get("/api/view")
        excel = upload(client, stream.getvalue(), "events.xlsx").json()
        assert excel["rows"][0]["source_event_id"] == "x"
        imported = upload(
            client, stream.getvalue(), "events.xlsx", token=excel["token"]
        ).json()
        payload = [
            {
                "id": "x",
                "timestamp": "2026-01-05T03:00-05:00",
                "floor": 0,
                "direction": "up",
            },
            {
                "id": "y",
                "timestamp": "2026-01-05T08:00+00:00",
                "floor": 3,
                "direction": "up",
            },
            {
                "id": "x",
                "timestamp": "2026-01-05T08:01+00:00",
                "floor": 0,
                "direction": "up",
            },
        ]
        invalid = client.post(
            "/api/dataset-import?source=Lobby+observations&filename=events.json",
            json=payload,
        ).json()
        assert invalid["duplicates"] == 1 and invalid["error_count"] == 2
        assert (
            client.post(
                "/api/dataset-import?source=Lobby+observations&filename=events.json",
                headers={"X-Import-Preview": invalid["token"]},
                json=payload,
            ).status_code
            == 422
        )
        assert (
            client.get(f"/api/datasets/{imported['id']}").json()[0]["source_event_id"]
            == "x"
        )

        ambiguous = upload(
            client,
            b"id,time,origin,direction\nb,2026-11-01T01:30,0,up\n",
            timezone="America/New_York",
        ).json()
        assert "daylight-saving" in ambiguous["errors"][0]["message"]
        assert upload(client, b"bad", "broken.xlsx").status_code == 422
        assert upload(client, b"x" * 1_048_577).status_code == 413
