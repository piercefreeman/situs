import csv
from io import StringIO

from iceaxe import func, select
import pytest

from situs import models
from situs.controllers.street_schedule_admin import _search_condition
from situs.controllers.street_schedule_admin import locate_closest_street_schedule
from situs.utilities import (
    StreetScheduleCsvParseError,
    StreetScheduleCsvParser,
)


def _csv_text(row: dict[str, str]) -> str:
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=StreetScheduleCsvParser.csv_columns)
    writer.writeheader()
    writer.writerow(row)
    return output.getvalue()


def _base_row() -> dict[str, str]:
    return {
        "CNN": "8753101",
        "Corridor": "Market St",
        "Limits": "Larkin St  -  Polk St",
        "CNNRightLeft": "L",
        "BlockSide": "SouthEast",
        "FullName": "Tuesday",
        "WeekDay": "Tues",
        "FromHour": "5",
        "ToHour": "6",
        "Week1": "1",
        "Week2": "1",
        "Week3": "1",
        "Week4": "1",
        "Week5": "1",
        "Holidays": "0",
        "BlockSweepID": "1640782",
        "Line": (
            "LINESTRING (-122.416291701103 37.777493843394, "
            "-122.416317106137 37.777410028361)"
        ),
    }


def test_split_limits_handles_schedule_delimiter():
    parser = StreetScheduleCsvParser()

    assert parser.split_limits("Larkin St  -  Polk St") == ("Larkin St", "Polk St")
    assert parser.split_limits("rona St End Loop") == ("rona St End Loop", None)


def test_parse_street_schedule_csv_uses_derived_fields_and_types():
    row = _base_row()
    [schedule] = StreetScheduleCsvParser().parse(_csv_text(row))

    assert schedule.cnn == 8753101
    assert schedule.limit_start == "Larkin St"
    assert schedule.limit_end == "Polk St"
    assert schedule.week1 is True
    assert schedule.holidays is False
    assert schedule.line_coordinate_count == 2
    assert schedule.line_coordinates == [
        -122.416291701103,
        37.777493843394,
        -122.416317106137,
        37.777410028361,
    ]


def test_parse_street_schedule_csv_keeps_blank_optional_fields_null():
    row = _base_row()
    row["BlockSide"] = ""
    row["Line"] = ""
    [schedule] = StreetScheduleCsvParser().parse(_csv_text(row))

    assert schedule.block_side is None
    assert schedule.line is None
    assert schedule.line_coordinates is None
    assert schedule.line_coordinate_count is None


def test_parse_street_schedule_csv_rejects_header_mismatch():
    with pytest.raises(StreetScheduleCsvParseError):
        StreetScheduleCsvParser().parse("CNN,Corridor\n1,Market St\n")


def test_street_schedule_search_condition_uses_iceaxe_query_builder():
    condition = _search_condition("Market")

    assert condition is not None

    query, variables = (
        select(func.count(models.StreetSchedule.id)).where(condition).build()
    )

    assert 'FROM "street_schedule"' in query
    assert '"street_schedule"."corridor" ILIKE $1' in query
    assert 'cast("street_schedule"."cnn" as character varying) ILIKE' in query
    assert variables == ["%Market%"] * 10


def test_locate_closest_street_schedule_returns_path_records_and_direction():
    weekday = models.StreetSchedule(
        id=1,
        cnn=8753101,
        corridor="North St",
        limits="A - B",
        cnn_right_left="L",
        full_name="Tuesday",
        week_day="Tues",
        from_hour=5,
        to_hour=6,
        week1=True,
        week2=True,
        week3=True,
        week4=True,
        week5=True,
        holidays=False,
        block_sweep_id=1640782,
        line="LINESTRING (-122.42 37.78, -122.41 37.78)",
        line_coordinates=[-122.42, 37.78, -122.41, 37.78],
        line_coordinate_count=2,
    )
    weekend = models.StreetSchedule(
        id=2,
        cnn=8753102,
        corridor="North St",
        limits="A - B",
        cnn_right_left="R",
        full_name="Wednesday",
        week_day="Wed",
        from_hour=6,
        to_hour=7,
        week1=True,
        week2=True,
        week3=True,
        week4=True,
        week5=True,
        holidays=False,
        block_sweep_id=1640783,
        line="LINESTRING (-122.42 37.78, -122.41 37.78)",
        line_coordinates=[-122.42, 37.78, -122.41, 37.78],
        line_coordinate_count=2,
    )
    south = models.StreetSchedule(
        id=3,
        cnn=8753103,
        corridor="South St",
        limits="C - D",
        cnn_right_left="L",
        full_name="Friday",
        week_day="Fri",
        from_hour=8,
        to_hour=9,
        week1=True,
        week2=True,
        week3=True,
        week4=True,
        week5=True,
        holidays=False,
        block_sweep_id=1640784,
        line="LINESTRING (-122.42 37.77, -122.41 37.77)",
        line_coordinates=[-122.42, 37.77, -122.41, 37.77],
        line_coordinate_count=2,
    )

    result = locate_closest_street_schedule(
        [weekday, weekend, south],
        latitude=37.7802,
        longitude=-122.415,
    )

    assert result.indexed_count == 3
    assert result.indexed_path_count == 2
    assert result.relative_direction == "North"
    assert result.distance_meters is not None
    assert result.distance_meters < result.max_distance_meters
    assert result.max_distance_meters == 25.0
    assert [row.id for row in result.rows] == [1, 2]
    assert result.rows[0].corridor == "North St"
    assert result.rows[0].line_coordinates == [-122.42, 37.78, -122.41, 37.78]


def test_locate_closest_street_schedule_rejects_match_past_max_distance():
    schedule = models.StreetSchedule(
        id=1,
        cnn=8753101,
        corridor="North St",
        limits="A - B",
        cnn_right_left="L",
        full_name="Tuesday",
        week_day="Tues",
        from_hour=5,
        to_hour=6,
        week1=True,
        week2=True,
        week3=True,
        week4=True,
        week5=True,
        holidays=False,
        block_sweep_id=1640782,
        line="LINESTRING (-122.42 37.78, -122.41 37.78)",
        line_coordinates=[-122.42, 37.78, -122.41, 37.78],
        line_coordinate_count=2,
    )

    result = locate_closest_street_schedule(
        [schedule],
        latitude=37.7803,
        longitude=-122.415,
    )

    assert result.indexed_count == 1
    assert result.indexed_path_count == 1
    assert result.rows == []
    assert result.relative_direction is None
    assert result.distance_meters is None
    assert result.max_distance_meters == 25.0
