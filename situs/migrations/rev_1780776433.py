from iceaxe.migrations.migrator import Migrator
from iceaxe.migrations.migration import MigrationRevisionBase
from iceaxe.sql_types import ColumnType, ConstraintType

class MigrationRevision(MigrationRevisionBase):
    """
    Migration auto-generated on 2026-06-06T13:07:13.478606.

    Context: street_schedule

    """
    up_revision: str = "1780776433"
    down_revision: str | None = None

    async def up(self, migrator: Migrator):
        # 
        # NEW TABLE: street_schedule
        # 
        await migrator.actor.add_table(table_name="street_schedule")
        await migrator.actor.add_column(table_name="street_schedule", column_name="id", explicit_data_type=ColumnType.SERIAL, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_not_null(table_name="street_schedule", column_name="id")
        await migrator.actor.add_column(table_name="street_schedule", column_name="cnn", explicit_data_type=ColumnType.INTEGER, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_not_null(table_name="street_schedule", column_name="cnn")
        await migrator.actor.add_column(table_name="street_schedule", column_name="corridor", explicit_data_type=ColumnType.VARCHAR, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_not_null(table_name="street_schedule", column_name="corridor")
        await migrator.actor.add_column(table_name="street_schedule", column_name="limits", explicit_data_type=ColumnType.VARCHAR, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_not_null(table_name="street_schedule", column_name="limits")
        await migrator.actor.add_column(table_name="street_schedule", column_name="limit_start", explicit_data_type=ColumnType.VARCHAR, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_column(table_name="street_schedule", column_name="limit_end", explicit_data_type=ColumnType.VARCHAR, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_column(table_name="street_schedule", column_name="cnn_right_left", explicit_data_type=ColumnType.VARCHAR, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_not_null(table_name="street_schedule", column_name="cnn_right_left")
        await migrator.actor.add_column(table_name="street_schedule", column_name="block_side", explicit_data_type=ColumnType.VARCHAR, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_column(table_name="street_schedule", column_name="full_name", explicit_data_type=ColumnType.VARCHAR, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_not_null(table_name="street_schedule", column_name="full_name")
        await migrator.actor.add_column(table_name="street_schedule", column_name="week_day", explicit_data_type=ColumnType.VARCHAR, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_not_null(table_name="street_schedule", column_name="week_day")
        await migrator.actor.add_column(table_name="street_schedule", column_name="from_hour", explicit_data_type=ColumnType.INTEGER, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_not_null(table_name="street_schedule", column_name="from_hour")
        await migrator.actor.add_column(table_name="street_schedule", column_name="to_hour", explicit_data_type=ColumnType.INTEGER, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_not_null(table_name="street_schedule", column_name="to_hour")
        await migrator.actor.add_column(table_name="street_schedule", column_name="week1", explicit_data_type=ColumnType.BOOLEAN, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_not_null(table_name="street_schedule", column_name="week1")
        await migrator.actor.add_column(table_name="street_schedule", column_name="week2", explicit_data_type=ColumnType.BOOLEAN, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_not_null(table_name="street_schedule", column_name="week2")
        await migrator.actor.add_column(table_name="street_schedule", column_name="week3", explicit_data_type=ColumnType.BOOLEAN, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_not_null(table_name="street_schedule", column_name="week3")
        await migrator.actor.add_column(table_name="street_schedule", column_name="week4", explicit_data_type=ColumnType.BOOLEAN, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_not_null(table_name="street_schedule", column_name="week4")
        await migrator.actor.add_column(table_name="street_schedule", column_name="week5", explicit_data_type=ColumnType.BOOLEAN, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_not_null(table_name="street_schedule", column_name="week5")
        await migrator.actor.add_column(table_name="street_schedule", column_name="holidays", explicit_data_type=ColumnType.BOOLEAN, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_not_null(table_name="street_schedule", column_name="holidays")
        await migrator.actor.add_column(table_name="street_schedule", column_name="block_sweep_id", explicit_data_type=ColumnType.INTEGER, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_not_null(table_name="street_schedule", column_name="block_sweep_id")
        await migrator.actor.add_column(table_name="street_schedule", column_name="line", explicit_data_type=ColumnType.VARCHAR, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_column(table_name="street_schedule", column_name="line_coordinates", explicit_data_type=ColumnType.DOUBLE_PRECISION, explicit_data_is_list=True, custom_data_type=None)
        await migrator.actor.add_column(table_name="street_schedule", column_name="line_coordinate_count", explicit_data_type=ColumnType.INTEGER, explicit_data_is_list=False, custom_data_type=None)
        await migrator.actor.add_constraint(table_name="street_schedule", columns=["id"], constraint=ConstraintType.PRIMARY_KEY, constraint_name="street_schedule_pkey", constraint_args=None)

    async def down(self, migrator: Migrator):
        await migrator.actor.drop_constraint(table_name="street_schedule", constraint_name="street_schedule_pkey")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="line_coordinate_count")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="line_coordinates")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="line")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="block_sweep_id")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="holidays")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="week5")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="week4")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="week3")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="week2")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="week1")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="to_hour")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="from_hour")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="week_day")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="full_name")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="block_side")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="cnn_right_left")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="limit_end")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="limit_start")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="limits")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="corridor")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="cnn")
        await migrator.actor.drop_column(table_name="street_schedule", column_name="id")
        await migrator.actor.drop_table(table_name="street_schedule")