from ...catalog import CustomSchemes
from ...configuration import Configuration
from ...models import CustomScheme


class DeleteCustomScheme:
    def __init__(self, configuration: Configuration, custom_schemes: CustomSchemes) -> None:
        self.kde_directory = configuration.data_home / "color-schemes"
        self.custom_schemes = custom_schemes

    def execute(self, scheme: CustomScheme) -> None:
        self.custom_schemes.path(scheme.slug).unlink(missing_ok=True)
        (self.kde_directory / f"{scheme.kde_name}.colors").unlink(missing_ok=True)
