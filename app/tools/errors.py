class DiagnosticToolError(Exception):
    def __init__(
        self,
        tool_name: str,
        message: str,
        *,
        code: str = "diagnostic_source_unavailable",
        retryable: bool = True,
    ) -> None:
        self.tool_name = tool_name
        self.code = code
        self.retryable = retryable
        super().__init__(message)
