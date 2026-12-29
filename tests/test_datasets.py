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


def test_invalid_times_cannot_commit_or_collapse_into_a_duplicate():
    data = (
        b"id,time,origin,destination\n"
        b"a,2026-01-05T08:00:00.123456Z,0,2\n"
        b"a,2026-01-05T08:00:00.1234567Z,0,2\n"
        b"b,2026-01-05T08:00+00:60,0,2\n"
    )
    with TestClient(create_app()) as client:
        client.get("/api/view")
        preview = upload(client, data).json()
        assert [error["row"] for error in preview["errors"]] == [3, 4]
        assert preview["duplicates"] == 0
        assert upload(client, data, token=preview["token"]).status_code == 422
        assert client.get("/api/datasets").json() == []


def test_json_never_overwrites_an_event_id_or_infers_from_invalid_direction():
    data = b"""[
        {"id":"a","id":"b","time":"2026-01-05T08:00Z","origin":0,"destination":2},
        {"id":"c","time":"2026-01-05T08:00Z","origin":0,"destination":2,"direction":false}
    ]"""
    with TestClient(create_app()) as client:
        client.get("/api/view")
        result = upload(client, data, "events.json").json()
        assert [error["row"] for error in result["errors"]] == [1, 2]
        assert result["added"] == 0


def test_import_version_is_reproducible_across_restart_and_formats(tmp_path):
    import json
    from zipfile import ZipFile

    path = tmp_path / "version.sqlite"
    with TestClient(create_app(database=path)) as client:
        initial = client.get("/api/view").json()
        key = client.cookies["floorcast"]
        first = upload(client).json()
        saved = upload(client, token=first["token"]).json()
        url = f"/api/datasets/{saved['id']}"
        prior = client.get(url).json()
        extra = (
            b'[{"id":"c","time":"2026-01-05T10:00+0530","floor":1,"direction":"down"}]'
        )
        pending = upload(client, extra, "extra.json").json()
        result = upload(client, extra, "extra.json", pending["token"]).json()
        assert result["version"] == 2
        assert upload(client, extra, "extra.json", pending["token"]).status_code == 409
    with TestClient(create_app(database=path)) as client:
        client.cookies.set("floorcast", key)
        assert client.get(url + "?version=1").json() == prior
        assert client.get(url + "?version=3").status_code == 404
        assert client.get(url + "?version=0").status_code == 422
        rows = client.get(url).json()
        assert [r["version"] for r in rows] == [1, 1, 2]
        assert rows[-1]["import_sha256"] == pending["sha256"]
        assert rows[-1]["observed_at"] == "2026-01-05T04:30:00.000000Z"
        for kind in ("csv", "xlsx", "json"):
            body = client.get(url + f"?version=1&format={kind}").content
            check = upload(client, body, "again." + kind).json()
            assert (check["added"], check["duplicates"], check["error_count"]) == (
                0,
                2,
                0,
            )
        archive = client.get(url + "/study.zip?version=1")
        with ZipFile(io.BytesIO(archive.content)) as package:
            study = json.loads(package.read("study.json"))
            assert study["archive"]["version"] == 1 and study["row_count"] == 2
            assert (
                package.read("calls.csv")
                == client.get(url + "?version=1&format=csv").content
            )
        assert client.get(url + "/study.zip?version=3").status_code == 404
        assert len(client.get(url + "/imports").json()) == 2
        history = client.get(url + "/imports?version=1").json()
        assert len(history) == 1 and history[0]["sha256"] == first["sha256"]
        client.put(
            "/api/config",
            json={"revision": initial["revision"], "scenario": initial["scenario"]},
        ).raise_for_status()
        assert upload(client).status_code == 422
        assert client.get(url + "?version=1").json() == prior
