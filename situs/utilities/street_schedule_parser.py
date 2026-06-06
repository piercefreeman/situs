import csv
import re
from io import StringIO
from typing import ClassVar

from situs import models


class StreetScheduleCsvParseError(ValueError):
    pass


class StreetScheduleCsvParser:
    csv_columns: ClassVar[list[str]] = [
        "CNN",
        "Corridor",
        "Limits",
        "CNNRightLeft",
        "BlockSide",
        "FullName",
        "WeekDay",
        "FromHour",
        "ToHour",
        "Week1",
        "Week2",
        "Week3",
        "Week4",
        "Week5",
        "Holidays",
        "BlockSweepID",
        "Line",
    ]
    linestring_re: ClassVar[re.Pattern[str]] = re.compile(
        r"^LINESTRING\s*\((?P<body>.*)\)$"
    )

    def parse(self, csv_text: str) -> list[models.StreetSchedule]:
        reader = csv.DictReader(StringIO(csv_text))
        if reader.fieldnames != self.csv_columns:
            raise StreetScheduleCsvParseError(
                "CSV columns must match Street_Sweeping_Schedule_20260606.csv"
            )

        rows = []
        for index, row in enumerate(reader, start=2):
            rows.append(self.parse_row(row, row_number=index))
        return rows

    def parse_row(
        self,
        row: dict[str, str],
        *,
        row_number: int,
    ) -> models.StreetSchedule:
        limit_start, limit_end = self.split_limits(row["Limits"])
        line_coordinates, line_coordinate_count = self.parse_linestring(
            row.get("Line"),
            row_number=row_number,
        )

        return models.StreetSchedule(
            cnn=self._parse_int(row, "CNN", row_number=row_number),
            corridor=row["Corridor"].strip(),
            limits=row["Limits"].strip(),
            limit_start=limit_start,
            limit_end=limit_end,
            cnn_right_left=row["CNNRightLeft"].strip(),
            block_side=self._clean_optional(row.get("BlockSide")),
            full_name=row["FullName"].strip(),
            week_day=row["WeekDay"].strip(),
            from_hour=self._parse_int(row, "FromHour", row_number=row_number),
            to_hour=self._parse_int(row, "ToHour", row_number=row_number),
            week1=self._parse_bool(row, "Week1", row_number=row_number),
            week2=self._parse_bool(row, "Week2", row_number=row_number),
            week3=self._parse_bool(row, "Week3", row_number=row_number),
            week4=self._parse_bool(row, "Week4", row_number=row_number),
            week5=self._parse_bool(row, "Week5", row_number=row_number),
            holidays=self._parse_bool(row, "Holidays", row_number=row_number),
            block_sweep_id=self._parse_int(row, "BlockSweepID", row_number=row_number),
            line=self._clean_optional(row.get("Line")),
            line_coordinates=line_coordinates,
            line_coordinate_count=line_coordinate_count,
        )

    def split_limits(self, value: str) -> tuple[str | None, str | None]:
        cleaned = value.strip()
        if not cleaned:
            return None, None

        parts = re.split(r"\s+-\s+", cleaned, maxsplit=1)
        if len(parts) == 2:
            return self._clean_optional(parts[0]), self._clean_optional(parts[1])
        return cleaned, None

    def parse_linestring(
        self,
        value: str | None,
        *,
        row_number: int,
    ) -> tuple[list[float] | None, int | None]:
        cleaned = self._clean_optional(value)
        if cleaned is None:
            return None, None

        match = self.linestring_re.match(cleaned)
        if not match:
            raise StreetScheduleCsvParseError(
                f"Row {row_number}: Line is not a LINESTRING"
            )

        coordinates: list[float] = []
        for pair in match.group("body").split(","):
            values = pair.strip().split()
            if len(values) != 2:
                raise StreetScheduleCsvParseError(
                    f"Row {row_number}: Line coordinate is not a longitude/latitude pair"
                )
            try:
                coordinates.extend([float(values[0]), float(values[1])])
            except ValueError as exc:
                raise StreetScheduleCsvParseError(
                    f"Row {row_number}: Line coordinate contains a non-number"
                ) from exc

        return coordinates, len(coordinates) // 2

    def _parse_int(self, row: dict[str, str], key: str, *, row_number: int) -> int:
        try:
            return int(row[key])
        except ValueError as exc:
            raise StreetScheduleCsvParseError(
                f"Row {row_number}: {key} must be an integer"
            ) from exc

    def _parse_bool(self, row: dict[str, str], key: str, *, row_number: int) -> bool:
        value = self._parse_int(row, key, row_number=row_number)
        if value not in {0, 1}:
            raise StreetScheduleCsvParseError(
                f"Row {row_number}: {key} must be 0 or 1"
            )
        return bool(value)

    def _clean_optional(self, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None
