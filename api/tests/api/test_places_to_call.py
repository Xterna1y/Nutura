"""Places on an official register that nobody has verified: listed apart, nearest first, to call.

Needs TEST_DATABASE_URL, like test_postgres.py.
"""

import uuid

import psycopg
import pytest

from tests.api.test_postgres import DATABASE_URL, pytestmark, run, sign_in  # noqa: F401
from tests.api.test_postgres_safety import become


@pytest.fixture
def add():
    """Adds a register place at a postcode. Everything added is removed afterwards."""
    ids = []
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:

        def _add(postcode, phone, **changes):
            row = {"availability": "draft", "source_type": "official_register", "description_en": "A home."}
            row |= {"category_code": "DAY_CARE", "also_provides": [], **changes}
            provider, service = str(uuid.uuid4()), str(uuid.uuid4())
            ids.append((provider, service))
            conn.execute(
                "insert into provider (id, stable_id, name, phone) values (%s, %s, 'Test', %s)",
                [provider, provider, phone],
            )
            conn.execute(
                """insert into service (id, stable_id, provider_id, category_code, name_en, name_ms,
                     description_en, area_name, postcode, location, availability, verification_status,
                     source_type, also_provides)
                   select %(id)s::uuid, %(id)s::uuid::text, %(provider)s, %(category_code)s, 'Test', 'Test',
                     %(description_en)s,
                     p.area_name, p.postcode, p.centroid, %(availability)s, 'unverified', %(source_type)s,
                     %(also_provides)s
                   from postcode_area p where p.postcode = %(postcode)s""",
                {**row, "id": service, "provider": provider, "postcode": postcode},
            )
            return service

        yield _add
        for provider, service in ids:
            conn.execute("delete from service where id = %s", [service])
            conn.execute("delete from provider where id = %s", [provider])


def found(result):
    return [p["service_id"] for p in result["to_call"]]


def test_lists_only_places_worth_a_call(sign_in, example, add):  # noqa: F811
    home = example["area"]["postcode"]
    also = ["DAY_CARE", "MEMORY_CLINIC"]
    here = add(home, "03-1000 0001", category_code="NURSING_HOME", also_provides=also)
    add(home, "03-1000 0002", source_type="provider_website")
    add(home, "03-1000 0003", description_en="")
    add(home, "03-1000 0004", availability="retired")
    add(home, "03-1000 0005", availability="active")  # on hold
    add(home, "03-1000 0006", category_code="MEMORY_CLINIC")  # not asked for
    add(home, None)
    client = sign_in()
    result = run(client, example)
    assert found(result) == [here]
    place = result["to_call"][0]
    assert place["phone"] == "03-1000 0001" and place["distance_km"] == 0
    assert place["also_provides"] == ["DAY_CARE"]  # the other type was not asked for
    assert place["service"]["last_verified_at"] is None
    assert here not in [i["service_id"] for i in result["confirmed"] + result["unconfirmed"]]
    assert client.get("/v1/recommendations/current").json() == result
    assert client.get(f"/v1/services/{here}").status_code == 200


def test_nearest_branch_within_the_chosen_distance(sign_in, example, add):  # noqa: F811
    with psycopg.connect(DATABASE_URL) as conn:
        sql = """select p.postcode, st_distance(p.centroid, h.centroid, false) / 1000 as km
                 from postcode_area p, postcode_area h where h.postcode = %s order by km"""
        places = conn.execute(sql, [example["area"]["postcode"]]).fetchall()
    limit = 10
    inside = [p for p, km in places if 0 < km <= limit]
    outside = next(p for p, km in places if km > limit)
    far, near = add(inside[-1], "03-2000 0001"), add(inside[0], "0320000001")  # one number, two branches
    other, too_far = add(inside[-1], "03-2000 0002"), add(outside, "03-2000 0003")
    client = sign_in()
    listed = found(run(client, {**example, "distance_limit_km": limit}))
    assert listed == [near, other] and far not in listed and too_far not in listed
    assert too_far in found(run(client, {**example, "distance_limit_km": "ANY"}))


def test_shows_at_most_ten(sign_in, example, add):  # noqa: F811
    for n in range(12):
        add(example["area"]["postcode"], f"03-3000 00{n:02}")
    assert len(found(run(sign_in(), example))) == 10


def test_a_caregiver_reads_register_places_but_cannot_change_them(sign_in, example, add):  # noqa: F811
    home = example["area"]["postcode"]
    listed = add(home, "03-4000 0001")
    others = [
        add(home, "03-4000 0002", source_type="provider_website"),
        add(home, "03-4000 0003", description_en=""),
    ]
    user = sign_in().headers["X-Test-User"]
    with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
        become(conn, user)
        seen = conn.execute("select id::text from service where id = any(%s::uuid[])", [[listed, *others]])
        assert seen.fetchall() == [(listed,)]
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("update service set name_en = 'x' where id = %s", [listed])
