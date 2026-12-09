import logging

from ...backends import LoginScreen
from ...errors import SafeError
from ...models import Appearance, BackendResult
from ...synchronization import Synchronization

logger = logging.getLogger(__name__)


class UpdateLoginScreen:
    """The login screen on its own, for the profile switcher: when it needs the administrator password, the switcher
    asks for it before fading the screen, and applies the rest of the look afterwards."""

    def __init__(self, login_screen: LoginScreen, synchronization: Synchronization) -> None:
        self.login_screen = login_screen
        self.synchronization = synchronization

    def needs_password(self, appearance: Appearance) -> bool:
        try:
            return self.login_screen.has_changes(appearance, self.synchronization.toolkits(appearance)) and self.login_screen.needs_password()
        except SafeError:
            # Applying will report it; nothing to ask a password for.
            return False

    def execute(self, appearance: Appearance) -> BackendResult:
        try:
            self.login_screen.update(appearance, self.synchronization.toolkits(appearance))
        except SafeError as error:
            return BackendResult(self.login_screen.key, self.login_screen.label, False, error.message)
        except Exception:
            logger.exception("Updating the login screen failed")
            return BackendResult(self.login_screen.key, self.login_screen.label, False, "Unexpected error. Details were written to the log file.")
        return BackendResult(self.login_screen.key, self.login_screen.label, True)
