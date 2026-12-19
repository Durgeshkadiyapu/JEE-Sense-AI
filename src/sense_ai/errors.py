class SenseAIError(Exception):
    """Base exception for Sense AI."""


class SourceIntegrityError(SenseAIError):
    """The source document cannot be safely processed."""


class EvidenceIntegrityError(SenseAIError):
    """Evidence failed an integrity invariant."""


class ConfigurationError(SenseAIError):
    """Configuration is invalid."""
