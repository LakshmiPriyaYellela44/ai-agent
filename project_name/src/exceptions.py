class ConfigurationError(Exception):
    """Exception raised for errors in the configuration."""
    def __init__(self, message):
        super().__init__(message)