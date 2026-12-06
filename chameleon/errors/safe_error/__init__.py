class SafeError(Exception):
    """An error whose message is safe to show to the user verbatim."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message
