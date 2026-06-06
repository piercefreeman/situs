from typing import Iterable, cast

from fastapi import Depends, File, UploadFile
from iceaxe import DBConnection, delete, func, or_, select
from iceaxe.mountaineer import DatabaseDependencies
from mountaineer import (
    APIException,
    ControllerBase,
    Metadata,
    RenderBase,
    passthrough,
    sideeffect,
)
from pydantic import BaseModel

from situs import models
from situs.utilities import (
    LineCoordinateGistIndex,
    StreetScheduleCsvParseError,
    StreetScheduleCsvParser,
)


DEFAULT_PAGE_SIZE = 25
MAX_PAGE_SIZE = 100
MAX_CLOSEST_STREET_DISTANCE_METERS = 25.0


class CsvUploadException(APIException):
    status_code: int = 400
    detail: str = "Invalid street sweeping CSV"


class CoordinateLookupException(APIException):
    status_code: int = 400
    detail: str = "Invalid latitude or longitude"


class StreetSchedulePreview(BaseModel):
    id: int
    cnn: int
    corridor: str
    limits: str
    limit_start: str | None
    limit_end: str | None
    cnn_right_left: str
    block_side: str | None
    full_name: str
    week_day: str
    from_hour: int
    to_hour: int
    week1: bool
    week2: bool
    week3: bool
    week4: bool
    week5: bool
    holidays: bool
    block_sweep_id: int
    line_coordinate_count: int | None


class StreetScheduleCoordinateMatch(StreetSchedulePreview):
    line: str | None
    line_coordinates: list[float] | None


class StreetSchedulePage(BaseModel):
    rows: list[StreetSchedulePreview]
    total_count: int
    page: int
    page_size: int
    search: str


class StreetScheduleImportResult(BaseModel):
    imported_count: int


class StreetScheduleCoordinateLookupResult(BaseModel):
    rows: list[StreetScheduleCoordinateMatch]
    indexed_count: int
    indexed_path_count: int
    relative_direction: str | None
    distance_meters: float | None
    max_distance_meters: float


class StreetScheduleAdminRender(RenderBase):
    rows: list[StreetSchedulePreview]
    total_count: int
    page: int
    page_size: int
    search: str


def _batched(
    items: list[models.StreetSchedule],
    batch_size: int,
) -> Iterable[list[models.StreetSchedule]]:
    for index in range(0, len(items), batch_size):
        yield items[index : index + batch_size]


def _clamp_page(page: int) -> int:
    return max(page, 1)


def _clamp_page_size(page_size: int) -> int:
    return min(max(page_size, 1), MAX_PAGE_SIZE)


def _search_condition(search: str) -> bool | None:
    cleaned = search.strip()
    if not cleaned:
        return None

    pattern = f"%{cleaned}%"
    return or_(
        models.StreetSchedule.corridor.ilike(pattern),
        models.StreetSchedule.limits.ilike(pattern),
        models.StreetSchedule.limit_start.ilike(pattern),
        models.StreetSchedule.limit_end.ilike(pattern),
        models.StreetSchedule.cnn_right_left.ilike(pattern),
        models.StreetSchedule.block_side.ilike(pattern),
        models.StreetSchedule.full_name.ilike(pattern),
        models.StreetSchedule.week_day.ilike(pattern),
        func.cast(models.StreetSchedule.cnn, str).ilike(pattern),
        func.cast(models.StreetSchedule.block_sweep_id, str).ilike(pattern),
    )


def _preview_from_schedule(
    schedule: models.StreetSchedule,
) -> StreetSchedulePreview:
    return StreetSchedulePreview.model_validate(schedule, from_attributes=True)


def _coordinate_match_from_schedule(
    schedule: models.StreetSchedule,
) -> StreetScheduleCoordinateMatch:
    return StreetScheduleCoordinateMatch.model_validate(schedule, from_attributes=True)


def locate_closest_street_schedule(
    schedules: Iterable[models.StreetSchedule],
    *,
    latitude: float,
    longitude: float,
    max_distance_meters: float = MAX_CLOSEST_STREET_DISTANCE_METERS,
) -> StreetScheduleCoordinateLookupResult:
    index = LineCoordinateGistIndex(schedules)
    closest_match = index.closest_match(
        latitude,
        longitude,
        max_distance_meters=max_distance_meters,
    )
    if closest_match is None:
        return StreetScheduleCoordinateLookupResult(
            rows=[],
            indexed_count=index.indexed_count,
            indexed_path_count=index.indexed_path_count,
            relative_direction=None,
            distance_meters=None,
            max_distance_meters=max_distance_meters,
        )

    closest_schedules = closest_match.records
    return StreetScheduleCoordinateLookupResult(
        rows=[
            _coordinate_match_from_schedule(schedule) for schedule in closest_schedules
        ],
        indexed_count=index.indexed_count,
        indexed_path_count=index.indexed_path_count,
        relative_direction=index.relative_cardinal_direction(
            closest_schedules[0],
            latitude,
            longitude,
        ),
        distance_meters=closest_match.distance_meters,
        max_distance_meters=max_distance_meters,
    )


def _page_from_render(page: StreetSchedulePage) -> StreetScheduleAdminRender:
    return StreetScheduleAdminRender(
        rows=page.rows,
        total_count=page.total_count,
        page=page.page,
        page_size=page.page_size,
        search=page.search,
        metadata=Metadata(title="Street Schedule Admin"),
    )


async def load_street_schedule_page(
    session: DBConnection,
    *,
    search: str = "",
    page: int = 1,
    page_size: int = DEFAULT_PAGE_SIZE,
) -> StreetSchedulePage:
    page = _clamp_page(page)
    page_size = _clamp_page_size(page_size)
    offset = (page - 1) * page_size
    search_condition = _search_condition(search)

    count_query = select(func.count(models.StreetSchedule.id))
    row_query = (
        select(models.StreetSchedule)
        .order_by(models.StreetSchedule.corridor, "ASC")
        .order_by(models.StreetSchedule.limit_start, "ASC")
        .order_by(models.StreetSchedule.id, "ASC")
        .limit(page_size)
        .offset(offset)
    )

    if search_condition is not None:
        count_query = count_query.where(search_condition)
        row_query = row_query.where(search_condition)

    total_counts = await session.exec(count_query)
    records = await session.exec(row_query)

    return StreetSchedulePage(
        rows=[_preview_from_schedule(record) for record in records],
        total_count=total_counts[0] if total_counts else 0,
        page=page,
        page_size=page_size,
        search=search.strip(),
    )


async def replace_street_schedules(
    session: DBConnection,
    schedules: list[models.StreetSchedule],
) -> int:
    async with session.transaction(ensure=True):
        await session.exec(delete(models.StreetSchedule))
        for batch in _batched(schedules, 5000):
            await session.insert(batch)
    return len(schedules)


class StreetScheduleAdminController(ControllerBase):
    url = "/admin/street-schedules/"
    view_path = "/app/admin/street-schedules/page.tsx"

    async def render(
        self,
        search: str = "",
        page: int = 1,
        page_size: int = DEFAULT_PAGE_SIZE,
        session: DBConnection = Depends(DatabaseDependencies.get_db_connection),
    ) -> StreetScheduleAdminRender:
        schedule_page = await load_street_schedule_page(
            session,
            search=search,
            page=page,
            page_size=page_size,
        )
        return _page_from_render(schedule_page)

    @sideeffect(exception_models=[CsvUploadException])
    async def import_street_schedules(
        self,
        file: UploadFile = File(...),
        session: DBConnection = Depends(DatabaseDependencies.get_db_connection),
    ) -> StreetScheduleImportResult:
        try:
            csv_text = (await file.read()).decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise CsvUploadException(detail="CSV must be UTF-8 encoded") from exc

        try:
            schedules = StreetScheduleCsvParser().parse(csv_text)
        except StreetScheduleCsvParseError as exc:
            raise CsvUploadException(detail=str(exc)) from exc

        imported_count = await replace_street_schedules(session, schedules)
        return StreetScheduleImportResult(imported_count=imported_count)

    @passthrough
    async def search_schedules(
        self,
        search: str = "",
        page: int = 1,
        page_size: int = DEFAULT_PAGE_SIZE,
        session: DBConnection = Depends(DatabaseDependencies.get_db_connection),
    ) -> StreetSchedulePage:
        return await load_street_schedule_page(
            session,
            search=search,
            page=page,
            page_size=page_size,
        )

    @passthrough(exception_models=[CoordinateLookupException])
    async def find_closest_schedule(
        self,
        latitude: float,
        longitude: float,
        session: DBConnection = Depends(DatabaseDependencies.get_db_connection),
    ) -> StreetScheduleCoordinateLookupResult:
        records = cast(
            list[models.StreetSchedule],
            await session.exec(select(models.StreetSchedule)),
        )
        try:
            return locate_closest_street_schedule(
                records,
                latitude=latitude,
                longitude=longitude,
            )
        except ValueError as exc:
            raise CoordinateLookupException(detail=str(exc)) from exc
