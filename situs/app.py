from mountaineer.app import AppController
from mountaineer.client_compiler.postcss import PostCSSBundler
from mountaineer.render import LinkAttribute, Metadata


from situs.controllers.detail import DetailController
from situs.controllers.home import HomeController
from situs.controllers.street_schedule_admin import StreetScheduleAdminController
from situs.controllers.street_schedule_map import StreetScheduleMapController

from situs.config import AppConfig

controller = AppController(
    config=AppConfig(),  # type: ignore
    global_metadata=Metadata(
        links=[LinkAttribute(rel="stylesheet", href="/static/app_main.css")]
    ),
    custom_builders=[
        PostCSSBundler(),
    ],
)


controller.register(HomeController())
controller.register(DetailController())
controller.register(StreetScheduleAdminController())
controller.register(StreetScheduleMapController())
