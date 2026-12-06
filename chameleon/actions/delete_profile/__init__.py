from ...models import ProfileEntry


class DeleteProfile:
    def execute(self, profile: ProfileEntry) -> None:
        profile.path.unlink(missing_ok=True)
