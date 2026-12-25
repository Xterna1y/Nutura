"""Module B against the real database. Needs TEST_DATABASE_URL, like test_postgres.py."""

import psycopg

from app.core import codes
from tests.api.test_flow import photo
from tests.api.test_postgres import DATABASE_URL, pytestmark, sign_in  # noqa: F401


def test_the_database_knows_every_hazard_in_the_contract():
    with psycopg.connect(DATABASE_URL) as conn:
        hazards = {code for (code,) in conn.execute("select code from hazard_class")}
        links = conn.execute("select hazard_code, category_code from hazard_category_map").fetchall()
    concerns = codes.load("concerns")
    assert hazards == {c["code"] for c in concerns}
    assert set(links) == {(c["code"], cat) for c in concerns for cat in c["categories"]}


def test_photo_problems_and_new_hazards_are_saved(sign_in):  # noqa: F811
    client = sign_in()
    files = [("photos", photo(brightness=0.1)), ("photos", photo(brightness=0.5))]
    data = {"room_type": "KITCHEN", "manual_concerns": ["FIRE_RISK"]}
    r = client.post("/v1/assessments", data=data, files=files)
    assert r.status_code == 201, r.text
    result = r.json()
    assert result["status"] == "partial"
    assert [(c["concern_code"], c["status"]) for c in result["concerns"]] == [
        ("FIRE_RISK", "confirmed"),
        ("LOW_LIGHT", "potential"),
    ]
