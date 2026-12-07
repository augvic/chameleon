from ...environment import LoginScreenHelper
from ...preferences import Preferences


class AllowUnattendedLoginScreen:
    """Lets Chameleon, and its profile switcher, update the login screen without asking for the password each time,
    after one administrator password; or takes that permission back."""

    def __init__(self, helper: LoginScreenHelper, preferences: Preferences) -> None:
        self.helper = helper
        self.preferences = preferences

    def is_allowed(self) -> bool:
        return self.preferences.login_screen_unattended()

    def execute(self, allowed: bool) -> bool:
        """Returns the permission now in force."""
        if allowed:
            self.helper.authorize()
        else:
            self.helper.revoke()
        self.preferences.set_login_screen_unattended(allowed)
        return allowed
