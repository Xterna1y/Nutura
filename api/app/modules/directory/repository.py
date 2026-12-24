"""Reads the service directory. Owner: Ki Hurn."""

from typing import Any, Protocol

from app.core.config import get_settings
from app.core.db import Row, Session
from app.modules.directory import seed_loader


class DirectoryRepository(Protocol):
    def area_of(self, postcode: str) -> str | None:
        """Area code for a Klang Valley postcode, or None if it is outside."""

    def candidates(self, postcode: str) -> list[Row]:
        """Active, verified services that have a description and a way to contact them.

        Adds distance_km, None when the address is not known, and covers_area. The engine does the rest."""

    def get(self, service_id: str) -> Row | None: ...


class MemoryDirectory:
    def area_of(self, postcode: str) -> str | None:
        place = seed_loader.postcodes().get(postcode)
        return place["area_code"] if place else None

    def _services(self) -> list[Row]:
        """The ones a caregiver may see. The database does this with its read policy."""
        found = seed_loader.services(get_settings().seed_services)
        return [s for s in found if s["status"] == "active" and s["verification_status"] == "verified"]

    def _row(self, s: Row) -> Row:
        return {**s, "last_verified_at": seed_loader.verified_on(s)}

    def candidates(self, postcode: str) -> list[Row]:
        here = seed_loader.postcodes()[postcode]
        return [
            {
                **self._row(s),
                "distance_km": seed_loader.distance_km(here, s),
                "covers_area": here["area_code"] in s["coverage"],
            }
            for s in self._services()
            if s["description_en"] and (s["phone"] or s["whatsapp"] or s["website"])
        ]

    def get(self, service_id: str) -> Row | None:
        return next((self._row(s) for s in self._services() if s["id"] == service_id), None)


# Column names follow Figure 4.4. They are given the API's and the engine's names here, so nothing
# above this layer changed.
_SELECT = """
select s.id::text, s.name_en, s.name_ms, s.description_en, s.category_code, s.also_provides,
       s.area_name, s.address, s.photos,
       s.delivery_mode in ('home', 'both') as home_based, s.wheelchair_access as step_free,
       s.transport, s.nursing_care, s.dementia_trained, s.secure_environment, s.personal_care,
       s.stages_served, s.availability as status, s.verification_status,
       (s.last_verified_at at time zone 'Asia/Kuala_Lumpur')::date as last_verified_at,
       s.source_type, s.source_url, s.is_demo,
       p.name as provider_name, coalesce(s.phone, p.phone) as phone,
       coalesce(s.whatsapp, p.whatsapp) as whatsapp, p.website,
       s.cost_min::float, s.cost_max::float, s.cost_unit, s.subsidy_accepted,
       array(select language_code from service_language x where x.service_id = s.id order by 1) as languages,
       array(select slot_code from service_schedule x where x.service_id = s.id order by 1) as schedule,
       coalesce((select jsonb_agg(jsonb_build_object(
                   'attribute', attribute, 'operator', operator, 'value', value) order by attribute, operator)
                 from eligibility_rule x where x.service_id = s.id), '[]') as rules
       {extra}
from service s
join provider p on p.id = s.provider_id
"""


class PostgresDirectory:
    def __init__(self, conn: Any):
        self.conn = conn

    def area_of(self, postcode: str) -> str | None:
        row = self.conn.execute(
            "select area_code from postcode_area where postcode = %s", [postcode]
        ).fetchone()
        return row["area_code"] if row else None

    def candidates(self, postcode: str) -> list[Row]:
        # false measures on a sphere, like seed_loader.distance_km.
        extra = """, st_distance(s.location, h.centroid, false) / 1000 as distance_km,
            exists(select 1 from service_coverage_area a
                   where a.service_id = s.id and a.area_code = h.area_code) as covers_area"""
        sql = _SELECT.format(extra=extra) + (
            "cross join (select centroid, area_code from postcode_area where postcode = %s) h "
            "where s.availability = 'active' and s.verification_status = 'verified' "
            "and s.description_en <> '' "
            "and coalesce(s.phone, s.whatsapp, p.phone, p.whatsapp, p.website) is not null"
        )
        return self.conn.execute(sql, [postcode]).fetchall()

    def get(self, service_id: str) -> Row | None:
        return self.conn.execute(_SELECT.format(extra="") + " where s.id = %s", [service_id]).fetchone()


def directory_repository(session: Session) -> DirectoryRepository:
    return PostgresDirectory(session.conn) if session.conn else MemoryDirectory()
