class error(Exception):
    def __init__(
        self,
        message: str = "Something went wrong",
        errors: list = [],
        stack: str = ""
    ):
        super().__init__(message)
        self.data = None
        self.message = message
        self.success = False
        self.errors = errors
        self.stack = stack

    def __str__(self):
        return f"{self.message}"