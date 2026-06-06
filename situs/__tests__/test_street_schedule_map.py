from situs import models
from situs.controllers.street_schedule_map import build_street_schedule_map_data


def _schedule(
    corridor: str,
    limits: str,
    line_coordinates: list[float],
    *,
    block_side: str,
) -> models.StreetSchedule:
    return models.StreetSchedule(
        cnn=1,
        corridor=corridor,
        limits=limits,
        cnn_right_left="L",
        block_side=block_side,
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
        line_coordinate_count=len(line_coordinates) // 2,
    )


def test_build_street_schedule_map_data_groups_paths_and_bounds():
    shared_coordinates = [-122.42, 37.77, -122.41, 37.78]
    rows = [
        _schedule("Market St", "A - B", shared_coordinates, block_side="North"),
        _schedule("Market St", "A - B", shared_coordinates, block_side="South"),
        _schedule(
            "Mission St",
            "C - D",
            [-122.43, 37.76, -122.42, 37.77],
            block_side="East",
        ),
    ]

    map_data = build_street_schedule_map_data(rows)

    assert map_data.total_records == 3
    assert map_data.total_paths == 2
    assert map_data.min_latitude == 37.76
    assert map_data.min_longitude == -122.43
    assert map_data.max_latitude == 37.78
    assert map_data.max_longitude == -122.41

    market_path = next(path for path in map_data.paths if path.corridor == "Market St")
    assert market_path.schedule_count == 2
    assert market_path.block_sides == ["North", "South"]


def test_build_street_schedule_map_data_filters_by_search():
    rows = [
        _schedule("Market St", "A - B", [-122.42, 37.77], block_side="North"),
        _schedule("Mission St", "C - D", [-122.43, 37.76], block_side="East"),
    ]

    map_data = build_street_schedule_map_data(rows, search="mission")

    assert map_data.total_records == 2
    assert map_data.total_paths == 1
    assert map_data.paths[0].corridor == "Mission St"
