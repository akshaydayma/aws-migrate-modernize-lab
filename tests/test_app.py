"""Unit tests: the DB layer is replaced by a tiny in-memory fake so the tests
run anywhere (laptop, CI) without MySQL."""
import io
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
import app as petcare  # noqa: E402


class FakeDB:
    def __init__(self):
        self.owners = {1: {"id": 1, "first_name": "Asha", "last_name": "Verma",
                           "phone": "9810000001", "city": "Mumbai"}}
        self.pets = {1: {"id": 1, "owner_id": 1, "name": "Bruno", "species": "dog",
                         "birth_date": None, "photo": None}}
        self.visits = []
        self.seq = {"owners": 1, "pets": 1, "visits": 0}

    def __call__(self, sql, args=None, one=False, write=False):
        s = " ".join(sql.split()).upper()
        args = args or ()
        if s == "SELECT 1":
            return {"1": 1}
        if s.startswith("SELECT * FROM OWNERS WHERE ID"):
            return self.owners.get(args[0])
        if s.startswith("SELECT * FROM OWNERS"):
            return list(self.owners.values())
        if s.startswith("SELECT * FROM PETS WHERE OWNER_ID"):
            return [p for p in self.pets.values() if p["owner_id"] == args[0]]
        if s.startswith("SELECT P.*"):
            p = self.pets.get(args[0])
            if not p:
                return None
            o = self.owners[p["owner_id"]]
            return {**p, "first_name": o["first_name"], "last_name": o["last_name"]}
        if s.startswith("SELECT ID FROM PETS"):
            return {"id": args[0]} if args[0] in self.pets else None
        if s.startswith("SELECT * FROM VISITS"):
            return [v for v in self.visits if v["pet_id"] == args[0]]
        if s.startswith("INSERT INTO OWNERS"):
            self.seq["owners"] += 1
            i = self.seq["owners"]
            self.owners[i] = dict(id=i, first_name=args[0], last_name=args[1],
                                  phone=args[2], city=args[3])
            return i
        if s.startswith("INSERT INTO PETS"):
            self.seq["pets"] += 1
            i = self.seq["pets"]
            self.pets[i] = dict(id=i, owner_id=args[0], name=args[1], species=args[2],
                                birth_date=args[3], photo=args[4])
            return i
        if s.startswith("INSERT INTO VISITS"):
            self.seq["visits"] += 1
            self.visits.append(dict(id=self.seq["visits"], pet_id=args[0],
                                    visit_date=args[1], description=args[2]))
            return self.seq["visits"]
        raise AssertionError(f"unhandled SQL: {sql}")


@pytest.fixture()
def client(monkeypatch, tmp_path):
    fake = FakeDB()
    monkeypatch.setattr(petcare, "query", fake)
    monkeypatch.setattr(petcare, "UPLOAD_DIR", str(tmp_path))
    petcare.app.config["TESTING"] = True
    return petcare.app.test_client()


def test_health_ok(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json["status"] == "ok"


def test_health_degraded_when_db_down(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("db down")
    monkeypatch.setattr(petcare, "query", boom)
    r = petcare.app.test_client().get("/health")
    assert r.status_code == 503


def test_index_lists_owners(client):
    r = client.get("/")
    assert r.status_code == 200 and b"Asha Verma" in r.data


def test_create_owner_and_pet_and_visit(client):
    r = client.post("/owners/new", data={"first_name": "Ravi", "last_name": "Iyer"})
    assert r.status_code == 302
    owner_url = r.headers["Location"]
    assert client.get(owner_url).status_code == 200

    r = client.post(owner_url + "/pets/new", data={"name": "Rocky", "species": "dog"})
    assert r.status_code == 302
    pet_url = r.headers["Location"]

    r = client.post(pet_url + "/visits/new",
                    data={"visit_date": "2026-11-01", "description": "Checkup"})
    assert r.status_code == 302
    assert b"Checkup" in client.get(pet_url).data


def test_owner_requires_names(client):
    assert client.post("/owners/new", data={"first_name": ""}).status_code == 400


def test_404s(client):
    assert client.get("/owners/999").status_code == 404
    assert client.get("/pets/999").status_code == 404


def test_photo_upload_saved_to_local_disk(client, tmp_path):
    data = {"name": "Snow", "species": "cat",
            "photo": (io.BytesIO(b"\x89PNG fake"), "snow.png")}
    r = client.post("/owners/1/pets/new", data=data, content_type="multipart/form-data")
    assert r.status_code == 302
    assert any(p.name.endswith("snow.png") for p in tmp_path.iterdir())


def test_bad_photo_type_rejected(client):
    data = {"name": "Bad", "photo": (io.BytesIO(b"x"), "evil.exe")}
    r = client.post("/owners/1/pets/new", data=data, content_type="multipart/form-data")
    assert r.status_code == 400
