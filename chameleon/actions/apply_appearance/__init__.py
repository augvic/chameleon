import dataclasses
import logging

from ...backends import Backend
from ...errors import SafeError
from ...models import Appearance, ApplyReport, BackendResult, ToolkitChoices
from ...synchronization import Synchronization
from ..create_backup import CreateBackup
from ..list_backups import ListBackups
from .folder_theme_builder import FolderThemeBuilder

logger = logging.getLogger(__name__)


class ApplyAppearance:
    def __init__(
        self,
        backends: list[Backend],
        synchronization: Synchronization,
        folder_theme_builder: FolderThemeBuilder,
        create_backup: CreateBackup,
        list_backups: ListBackups,
    ) -> None:
        self.backends = backends
        self.synchronization = synchronization
        self.folder_theme_builder = folder_theme_builder
        self.create_backup = create_backup
        self.list_backups = list_backups

    def execute(self, appearance: Appearance, skipping: frozenset[str] = frozenset()) -> ApplyReport:
        """Applies the appearance with every available backend except the ones whose keys are in skipping."""
        report = ApplyReport()
        self.ensure_original_backup()
        report.backup_identifier = self.create_backup.execute(f"Before applying “{appearance.name}”", automatic=True).identifier
        toolkits = self.prepare_folder_colors(appearance, self.synchronization.toolkits(appearance), report)
        resolved = self.synchronization.resolve(appearance, toolkits.gtk_icon_theme)
        for backend in self.backends:
            if backend.key in skipping or not backend.is_available():
                continue
            report.results.append(self.apply_one(backend, resolved, toolkits))
        return report

    def ensure_original_backup(self) -> None:
        if not self.list_backups.has_original():
            self.create_backup.execute("Original configuration", is_original=True)

    def prepare_folder_colors(self, appearance: Appearance, toolkits: ToolkitChoices, report: ApplyReport) -> ToolkitChoices:
        """Folders take the accent color in any icon theme drawn with SVG, in the variant each toolkit uses; themes
        without SVG folders keep their own."""
        variants = [variant for variant in dict.fromkeys((toolkits.gtk_icon_theme, toolkits.qt_icon_theme)) if variant]
        if not variants:
            return toolkits
        built: dict[str, str] = {}
        problem = ""
        for variant in variants:
            try:
                built[variant] = self.folder_theme_builder.build(variant, appearance.colors.accent)
            except SafeError as error:
                built[variant], problem = variant, error.message
        report.results.append(BackendResult("folder_colors", "Folder colors", True, problem))
        return dataclasses.replace(
            toolkits,
            gtk_icon_theme=built.get(toolkits.gtk_icon_theme, toolkits.gtk_icon_theme),
            qt_icon_theme=built.get(toolkits.qt_icon_theme, toolkits.qt_icon_theme),
        )

    def apply_one(self, backend: Backend, resolved: Appearance, toolkits: ToolkitChoices) -> BackendResult:
        try:
            backend.apply(resolved, toolkits)
        except SafeError as error:
            return BackendResult(backend.key, backend.label, False, error.message)
        except Exception:
            logger.exception("Applying %s failed", backend.key)
            return BackendResult(backend.key, backend.label, False, "Unexpected error. Details were written to the log file.")
        return BackendResult(backend.key, backend.label, True)
