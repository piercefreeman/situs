import csv
from io import StringIO

from iceaxe import func, select
import pytest

from situs import models
from situs.controllers.street_schedule_admin import _search_condition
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
