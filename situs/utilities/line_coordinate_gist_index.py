from __future__ import annotations

from dataclasses import dataclass
from heapq import heappop, heappush
from itertools import count
from math import atan2, cos, degrees, hypot, inf, isfinite, radians
from typing import Generic, Iterable, Protocol, Sequence, TypeVar


EARTH_RADIUS_METERS = 6_371_008.8
CARDINAL_DIRECTIONS = (
    "East",
    "NorthEast",
    "North",
    "NorthWest",
    "West",
    "SouthWest",
    "South",
    "SouthEast",
)


class LineCoordinateRecord(Protocol):
    @property
    def line_coordinates(self) -> Sequence[float] | None: ...


RecordT = TypeVar("RecordT", bound=LineCoordinateRecord)
ItemT = TypeVar("ItemT")


@dataclass(frozen=True)
class _Point:
    longitude: float
    latitude: float


@dataclass(frozen=True)
class _BoundingBox:
    min_longitude: float
    min_latitude: float
    max_longitude: float
    max_latitude: float

    @classmethod
    def from_points(cls, points: Sequence[_Point]) -> _BoundingBox:
        return cls(
            min_longitude=min(point.longitude for point in points),
            min_latitude=min(point.latitude for point in points),
            max_longitude=max(point.longitude for point in points),
            max_latitude=max(point.latitude for point in points),
        )

    @classmethod
    def covering(cls, boxes: Sequence[_BoundingBox]) -> _BoundingBox:
        return cls(
            min_longitude=min(box.min_longitude for box in boxes),
            min_latitude=min(box.min_latitude for box in boxes),
            max_longitude=max(box.max_longitude for box in boxes),
            max_latitude=max(box.max_latitude for box in boxes),
        )

    @property
    def center_longitude(self) -> float:
        return (self.min_longitude + self.max_longitude) / 2

    @property
    def center_latitude(self) -> float:
        return (self.min_latitude + self.max_latitude) / 2

    def lower_bound_distance_meters(
        self,
        *,
        latitude: float,
        longitude: float,
    ) -> float:
        nearest_longitude = _clamp(
            longitude,
            self.min_longitude,
            self.max_longitude,
        )
        nearest_latitude = _clamp(
            latitude,
            self.min_latitude,
            self.max_latitude,
        )
        return _projected_distance_meters(
            query_latitude=latitude,
            query_longitude=longitude,
            latitude=nearest_latitude,
            longitude=nearest_longitude,
        )


@dataclass(frozen=True)
class _GistEntry(Generic[RecordT]):
    records: tuple[RecordT, ...]
    points: tuple[_Point, ...]
    bbox: _BoundingBox
    sequence_index: int


@dataclass(frozen=True)
class _GistNode(Generic[RecordT]):
    bbox: _BoundingBox
    children: tuple[_GistNode[RecordT], ...] = ()
    entries: tuple[_GistEntry[RecordT], ...] = ()

    @property
    def is_leaf(self) -> bool:
        return bool(self.entries)


@dataclass(frozen=True)
class LineCoordinateGistMatch(Generic[RecordT]):
    records: tuple[RecordT, ...]
    distance_meters: float


class LineCoordinateGistIndex(Generic[RecordT]):
    """
    In-memory GiST/R-tree style index for records with LINESTRING coordinates.

    The table parser stores coordinates as a flat `[longitude, latitude, ...]`
    list. This index stores each record's minimum bounding rectangle in a packed
    tree, then computes exact point-to-linestring distance only for candidates
    whose boxes can still beat the current closest path. Multiple records with
    the exact same coordinate path share one indexed entry.
    """

    def __init__(
        self,
        records: Iterable[RecordT],
        *,
        max_node_size: int = 16,
    ) -> None:
        if max_node_size < 2:
            raise ValueError("max_node_size must be at least 2")

        self.max_node_size = max_node_size

        records_by_path: dict[tuple[float, ...], list[RecordT]] = {}
        sequence_by_path: dict[tuple[float, ...], int] = {}
        for index, record in enumerate(records):
            coordinates = record.line_coordinates
            if not coordinates:
                continue

            path_key = _path_key(coordinates)
            records_by_path.setdefault(path_key, []).append(record)
            sequence_by_path.setdefault(path_key, index)

        entries = [
            self._entry_from_path(path_key, grouped_records, sequence_by_path[path_key])
            for path_key, grouped_records in records_by_path.items()
        ]

        self._entries = tuple(entries)
        self._root = self._build_tree(self._entries)

    @property
    def indexed_count(self) -> int:
        return sum(len(entry.records) for entry in self._entries)

    @property
    def indexed_path_count(self) -> int:
        return len(self._entries)

    def closest(
        self,
        latitude: float,
        longitude: float,
        *,
        max_distance_meters: float | None = None,
    ) -> tuple[RecordT, ...] | None:
        """
        Return all records on the closest indexed path to `latitude, longitude`.
        """

        match = self.closest_match(
            latitude,
            longitude,
            max_distance_meters=max_distance_meters,
        )
        return match.records if match is not None else None

    def closest_match(
        self,
        latitude: float,
        longitude: float,
        *,
        max_distance_meters: float | None = None,
    ) -> LineCoordinateGistMatch[RecordT] | None:
        """
        Return the closest indexed path and its exact point-to-line distance.
        """

        query_latitude = _validate_latitude(latitude)
        query_longitude = _validate_longitude(longitude)
        distance_cutoff = _validate_max_distance_meters(max_distance_meters)
        if self._root is None:
            return None

        best_entry: _GistEntry[RecordT] | None = None
        best_distance = distance_cutoff if distance_cutoff is not None else inf
        next_queue_index = count()
        queue: list[tuple[float, int, _GistNode[RecordT]]] = [
            (0.0, next(next_queue_index), self._root)
        ]

        while queue:
            lower_bound, _, node = heappop(queue)
            if lower_bound > best_distance:
                continue

            if node.is_leaf:
                for entry in node.entries:
                    entry_lower_bound = entry.bbox.lower_bound_distance_meters(
                        latitude=query_latitude,
                        longitude=query_longitude,
                    )
                    if entry_lower_bound > best_distance:
                        continue

                    distance = _linestring_distance_meters(
                        points=entry.points,
                        query_latitude=query_latitude,
                        query_longitude=query_longitude,
                    )
                    if (
                        best_entry is None
                        or distance < best_distance
                        or (
                            distance == best_distance
                            and entry.sequence_index < best_entry.sequence_index
                        )
                    ):
                        best_entry = entry
                        best_distance = distance
                continue

            for child in node.children:
                child_lower_bound = child.bbox.lower_bound_distance_meters(
                    latitude=query_latitude,
                    longitude=query_longitude,
                )
                if child_lower_bound <= best_distance:
                    heappush(
                        queue,
                        (child_lower_bound, next(next_queue_index), child),
                    )

        if best_entry is None:
            return None

        return LineCoordinateGistMatch(
            records=best_entry.records,
            distance_meters=best_distance,
        )

    def relative_cardinal_direction(
        self,
        record: RecordT,
        latitude: float,
        longitude: float,
    ) -> str | None:
        """
        Return the `block_side`-style direction of a point relative to a record.
        """

        query_latitude = _validate_latitude(latitude)
        query_longitude = _validate_longitude(longitude)
        coordinates = record.line_coordinates
        if not coordinates:
            return None

        points = _points_from_line_coordinates(coordinates)
        offset_x, offset_y, distance = _nearest_linestring_offset_meters(
            points=points,
            query_latitude=query_latitude,
            query_longitude=query_longitude,
        )
        if distance == 0:
            return None

        return _cardinal_direction_from_offset(offset_x=offset_x, offset_y=offset_y)

    def _entry_from_path(
        self,
        path_key: tuple[float, ...],
        records: Sequence[RecordT],
        sequence_index: int,
    ) -> _GistEntry[RecordT]:
        points = _points_from_line_coordinates(path_key)
        return _GistEntry(
            records=tuple(records),
            points=points,
            bbox=_BoundingBox.from_points(points),
            sequence_index=sequence_index,
        )

    def _build_tree(
        self,
        entries: Sequence[_GistEntry[RecordT]],
    ) -> _GistNode[RecordT] | None:
        if not entries:
            return None

        sorted_entries = _sort_by_widest_axis(entries)
        nodes = tuple(
            _leaf_node(chunk) for chunk in _chunks(sorted_entries, self.max_node_size)
        )

        while len(nodes) > 1:
            sorted_nodes = _sort_nodes_by_widest_axis(nodes)
            nodes = tuple(
                _branch_node(chunk)
                for chunk in _chunks(sorted_nodes, self.max_node_size)
            )

        return nodes[0]


def _leaf_node(entries: Sequence[_GistEntry[RecordT]]) -> _GistNode[RecordT]:
    return _GistNode(
        bbox=_BoundingBox.covering(tuple(entry.bbox for entry in entries)),
        entries=tuple(entries),
    )


def _branch_node(children: Sequence[_GistNode[RecordT]]) -> _GistNode[RecordT]:
    return _GistNode(
        bbox=_BoundingBox.covering(tuple(child.bbox for child in children)),
        children=tuple(children),
    )


def _chunks(items: Sequence[ItemT], size: int) -> Iterable[tuple[ItemT, ...]]:
    for index in range(0, len(items), size):
        yield tuple(items[index : index + size])


def _sort_by_widest_axis(
    entries: Sequence[_GistEntry[RecordT]],
) -> tuple[_GistEntry[RecordT], ...]:
    boxes = tuple(entry.bbox for entry in entries)
    if _longitude_spread(boxes) >= _latitude_spread(boxes):
        return tuple(sorted(entries, key=lambda entry: entry.bbox.center_longitude))

    return tuple(sorted(entries, key=lambda entry: entry.bbox.center_latitude))


def _sort_nodes_by_widest_axis(
    nodes: Sequence[_GistNode[RecordT]],
) -> tuple[_GistNode[RecordT], ...]:
    boxes = tuple(node.bbox for node in nodes)
    if _longitude_spread(boxes) >= _latitude_spread(boxes):
        return tuple(sorted(nodes, key=lambda node: node.bbox.center_longitude))

    return tuple(sorted(nodes, key=lambda node: node.bbox.center_latitude))


def _longitude_spread(boxes: Sequence[_BoundingBox]) -> float:
    return max(box.center_longitude for box in boxes) - min(
        box.center_longitude for box in boxes
    )


def _latitude_spread(boxes: Sequence[_BoundingBox]) -> float:
    return max(box.center_latitude for box in boxes) - min(
        box.center_latitude for box in boxes
    )


def _points_from_line_coordinates(coordinates: Sequence[float]) -> tuple[_Point, ...]:
    if len(coordinates) % 2 != 0:
        raise ValueError("line_coordinates must contain longitude/latitude pairs")

    points: list[_Point] = []
    for index in range(0, len(coordinates), 2):
        longitude = _validate_longitude(coordinates[index])
        latitude = _validate_latitude(coordinates[index + 1])
        points.append(_Point(longitude=longitude, latitude=latitude))

    if not points:
        raise ValueError("line_coordinates must contain at least one coordinate pair")

    return tuple(points)


def _path_key(coordinates: Sequence[float]) -> tuple[float, ...]:
    _points_from_line_coordinates(coordinates)
    return tuple(float(coordinate) for coordinate in coordinates)


def _linestring_distance_meters(
    *,
    points: Sequence[_Point],
    query_latitude: float,
    query_longitude: float,
) -> float:
    if len(points) == 1:
        return _projected_distance_meters(
            query_latitude=query_latitude,
            query_longitude=query_longitude,
            latitude=points[0].latitude,
            longitude=points[0].longitude,
        )

    return min(
        _segment_distance_meters(
            start=start,
            end=end,
            query_latitude=query_latitude,
            query_longitude=query_longitude,
        )
        for start, end in zip(points, points[1:])
    )


def _nearest_linestring_offset_meters(
    *,
    points: Sequence[_Point],
    query_latitude: float,
    query_longitude: float,
) -> tuple[float, float, float]:
    if len(points) == 1:
        point_x, point_y = _project_to_query_meters(
            query_latitude=query_latitude,
            query_longitude=query_longitude,
            latitude=points[0].latitude,
            longitude=points[0].longitude,
        )
        return -point_x, -point_y, hypot(point_x, point_y)

    best_offset_x = 0.0
    best_offset_y = 0.0
    best_distance = inf
    for start, end in zip(points, points[1:]):
        offset_x, offset_y, distance = _segment_offset_meters(
            start=start,
            end=end,
            query_latitude=query_latitude,
            query_longitude=query_longitude,
        )
        if distance < best_distance:
            best_offset_x = offset_x
            best_offset_y = offset_y
            best_distance = distance

    return best_offset_x, best_offset_y, best_distance


def _segment_distance_meters(
    *,
    start: _Point,
    end: _Point,
    query_latitude: float,
    query_longitude: float,
) -> float:
    _, _, distance = _segment_offset_meters(
        start=start,
        end=end,
        query_latitude=query_latitude,
        query_longitude=query_longitude,
    )
    return distance


def _segment_offset_meters(
    *,
    start: _Point,
    end: _Point,
    query_latitude: float,
    query_longitude: float,
) -> tuple[float, float, float]:
    start_x, start_y = _project_to_query_meters(
        query_latitude=query_latitude,
        query_longitude=query_longitude,
        latitude=start.latitude,
        longitude=start.longitude,
    )
    end_x, end_y = _project_to_query_meters(
        query_latitude=query_latitude,
        query_longitude=query_longitude,
        latitude=end.latitude,
        longitude=end.longitude,
    )
    segment_x = end_x - start_x
    segment_y = end_y - start_y
    segment_length_squared = segment_x**2 + segment_y**2

    if segment_length_squared == 0:
        return -start_x, -start_y, hypot(start_x, start_y)

    projected_fraction = (
        -(start_x * segment_x + start_y * segment_y) / segment_length_squared
    )
    projected_fraction = _clamp(projected_fraction, 0.0, 1.0)
    closest_x = start_x + projected_fraction * segment_x
    closest_y = start_y + projected_fraction * segment_y
    return -closest_x, -closest_y, hypot(closest_x, closest_y)


def _cardinal_direction_from_offset(*, offset_x: float, offset_y: float) -> str | None:
    if offset_x == 0 and offset_y == 0:
        return None

    angle = (degrees(atan2(offset_y, offset_x)) + 360) % 360
    direction_index = int((angle + 22.5) // 45) % len(CARDINAL_DIRECTIONS)
    return CARDINAL_DIRECTIONS[direction_index]


def _projected_distance_meters(
    *,
    query_latitude: float,
    query_longitude: float,
    latitude: float,
    longitude: float,
) -> float:
    x, y = _project_to_query_meters(
        query_latitude=query_latitude,
        query_longitude=query_longitude,
        latitude=latitude,
        longitude=longitude,
    )
    return hypot(x, y)


def _project_to_query_meters(
    *,
    query_latitude: float,
    query_longitude: float,
    latitude: float,
    longitude: float,
) -> tuple[float, float]:
    longitude_delta = radians(longitude - query_longitude)
    latitude_delta = radians(latitude - query_latitude)
    query_latitude_radians = radians(query_latitude)
    return (
        EARTH_RADIUS_METERS * longitude_delta * cos(query_latitude_radians),
        EARTH_RADIUS_METERS * latitude_delta,
    )


def _validate_latitude(value: float) -> float:
    latitude = float(value)
    if not isfinite(latitude) or latitude < -90 or latitude > 90:
        raise ValueError("latitude must be a finite value between -90 and 90")
    return latitude


def _validate_longitude(value: float) -> float:
    longitude = float(value)
    if not isfinite(longitude) or longitude < -180 or longitude > 180:
        raise ValueError("longitude must be a finite value between -180 and 180")
    return longitude


def _validate_max_distance_meters(value: float | None) -> float | None:
    if value is None:
        return None

    distance = float(value)
    if not isfinite(distance) or distance < 0:
        raise ValueError("max_distance_meters must be a non-negative finite value")
    return distance


def _clamp(value: float, lower: float, upper: float) -> float:
    return min(max(value, lower), upper)
