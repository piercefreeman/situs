import pytest

from situs import models
from situs.utilities import LineCoordinateGistIndex


def _schedule(
    corridor: str,
    line_coordinates: list[float] | None,
) -> models.StreetSchedule:
    return models.StreetSchedule(
        cnn=1,
        corridor=corridor,
        limits=corridor,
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
        block_sweep_id=1,
        line_coordinates=line_coordinates,
        line_coordinate_count=(
            len(line_coordinates) // 2 if line_coordinates is not None else None
        ),
    )


def test_line_coordinate_gist_index_returns_closest_table_record():
    south = _schedule(
        "South",
        [-122.42, 37.77, -122.41, 37.77],
    )
    north = _schedule(
        "North",
        [-122.42, 37.78, -122.41, 37.78],
    )

    index = LineCoordinateGistIndex([south, north])

    assert index.indexed_count == 2
    assert index.closest(37.7702, -122.415) is south
    assert index.closest(37.7798, -122.415) is north


def test_line_coordinate_gist_index_uses_exact_distance_to_line_segment():
    horizontal = _schedule(
        "Horizontal",
        [-122.50, 37.00, -122.00, 37.00],
    )
    nearby_endpoint = _schedule(
        "Nearby endpoint",
        [-122.25, 37.01, -122.25, 37.011],
    )

    index = LineCoordinateGistIndex([nearby_endpoint, horizontal])

    assert index.closest(37.0001, -122.25) is horizontal


def test_line_coordinate_gist_index_skips_records_without_line_coordinates():
    missing_line = _schedule("Missing line", None)

    index = LineCoordinateGistIndex([missing_line])

    assert index.indexed_count == 0
    assert index.closest(37.77, -122.41) is None


def test_line_coordinate_gist_index_rejects_invalid_coordinate_shape():
    broken_line = _schedule("Broken line", [-122.41])

    with pytest.raises(ValueError, match="longitude/latitude pairs"):
        LineCoordinateGistIndex([broken_line])
