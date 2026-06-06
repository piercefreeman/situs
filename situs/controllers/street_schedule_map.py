from hashlib import sha1
from typing import Iterable, cast

from fastapi import Depends
from iceaxe import DBConnection, select
from iceaxe.mountaineer import DatabaseDependencies
from mountaineer import ControllerBase, Metadata, RenderBase, passthrough
from pydantic import BaseModel

from situs import models


DEFAULT_MAP_PATH_LIMIT = 15_000


class StreetScheduleMapPath(BaseModel):
    path_id: str
    cnn: int
    corridor: str
    limits: str
    block_sides: list[str]
    schedule_count: int
    line_coordinates: list[float]
    line_coordinate_count: int


class StreetScheduleMapData(BaseModel):
    paths: list[StreetScheduleMapPath]
    total_records: int
    total_paths: int
    min_latitude: float | None
    min_longitude: float | None
    max_latitude: float | None
    max_longitude: float | None


class StreetScheduleMapRender(RenderBase):
    pass


def _path_id(coordinates: Iterable[float]) -> str:
    value = ",".join(f"{coordinate:.12f}" for coordinate in coordinates)
    return sha1(value.encode("utf-8")).hexdigest()[:12]


def _matches_search(schedule: models.StreetSchedule, search: str) -> bool:
    if not search:
        return True

    fields = (
        schedule.corridor,
        schedule.limits,
        schedule.limit_start,
        schedule.limit_end,
        schedule.full_name,
        schedule.week_day,
        schedule.block_side,
        schedule.cnn_right_left,
        str(schedule.cnn),
        str(schedule.block_sweep_id),
    )
    return any(search in (field or "").lower() for field in fields)


def build_street_schedule_map_data(
    schedules: Iterable[models.StreetSchedule],
    *,
    search: str = "",
    limit: int = DEFAULT_MAP_PATH_LIMIT,
) -> StreetScheduleMapData:
    cleaned_search = search.strip().lower()
    path_groups: dict[tuple[float, ...], list[models.StreetSchedule]] = {}
    total_records = 0

    for schedule in schedules:
        total_records += 1
        coordinates = schedule.line_coordinates
        if not coordinates or not _matches_search(schedule, cleaned_search):
            continue

        path_groups.setdefault(tuple(coordinates), []).append(schedule)

    min_latitude: float | None = None
    min_longitude: float | None = None
    max_latitude: float | None = None
    max_longitude: float | None = None
    paths: list[StreetScheduleMapPath] = []

    for coordinates, grouped_schedules in path_groups.items():
        first_schedule = grouped_schedules[0]
        path_longitudes = coordinates[0::2]
        path_latitudes = coordinates[1::2]

        path_min_longitude = min(path_longitudes)
        path_min_latitude = min(path_latitudes)
        path_max_longitude = max(path_longitudes)
        path_max_latitude = max(path_latitudes)

        min_longitude = (
            path_min_longitude
            if min_longitude is None
            else min(min_longitude, path_min_longitude)
        )
        min_latitude = (
            path_min_latitude
            if min_latitude is None
            else min(min_latitude, path_min_latitude)
        )
        max_longitude = (
            path_max_longitude
            if max_longitude is None
            else max(max_longitude, path_max_longitude)
        )
        max_latitude = (
            path_max_latitude
            if max_latitude is None
            else max(max_latitude, path_max_latitude)
        )

        block_sides = sorted(
            {
                schedule.block_side
                for schedule in grouped_schedules
                if schedule.block_side is not None
            }
        )
        paths.append(
            StreetScheduleMapPath(
                path_id=_path_id(coordinates),
                cnn=first_schedule.cnn,
                corridor=first_schedule.corridor,
                limits=first_schedule.limits,
                block_sides=block_sides,
                schedule_count=len(grouped_schedules),
                line_coordinates=list(coordinates),
                line_coordinate_count=len(coordinates) // 2,
            )
        )

    paths.sort(key=lambda path: (path.corridor, path.limits, path.cnn, path.path_id))

    return StreetScheduleMapData(
        paths=paths[:limit],
        total_records=total_records,
        total_paths=len(path_groups),
        min_latitude=min_latitude,
        min_longitude=min_longitude,
        max_latitude=max_latitude,
        max_longitude=max_longitude,
    )


class StreetScheduleMapController(ControllerBase):
    url = "/admin/street-schedule-map/"
    view_path = "/app/admin/street-schedule-map/page.tsx"

    async def render(self) -> StreetScheduleMapRender:
        return StreetScheduleMapRender(
            metadata=Metadata(title="Street Schedule Map Debug"),
        )

    @passthrough
    async def load_map_paths(
        self,
        search: str = "",
        limit: int = DEFAULT_MAP_PATH_LIMIT,
        session: DBConnection = Depends(DatabaseDependencies.get_db_connection),
    ) -> StreetScheduleMapData:
        records = cast(
            list[models.StreetSchedule],
            await session.exec(select(models.StreetSchedule)),
        )
        return build_street_schedule_map_data(
            records,
            search=search,
            limit=limit,
        )
