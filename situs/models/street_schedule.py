from iceaxe import Field, TableBase


class StreetSchedule(TableBase):
    table_name = "street_schedule"

    id: int | None = Field(default=None, primary_key=True)
    cnn: int
    corridor: str
    limits: str
    limit_start: str | None = Field(default=None)
    limit_end: str | None = Field(default=None)
    cnn_right_left: str
    block_side: str | None = Field(default=None)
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
    line: str | None = Field(default=None)
    line_coordinates: list[float] | None = Field(default=None)
    line_coordinate_count: int | None = Field(default=None)
