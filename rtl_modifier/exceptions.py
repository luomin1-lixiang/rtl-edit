"""
Custom exception classes with context fields for detailed error reporting.
"""


class RTLModifierError(Exception):
    """Base exception for RTL Modifier Tool."""

    def __init__(self, message, operation=None, file_path=None, line_number=None,
                 signal_name=None, suggestion=None):
        self.message = message
        self.operation = operation
        self.file_path = file_path
        self.line_number = line_number
        self.signal_name = signal_name
        self.suggestion = suggestion
        super().__init__(self._format_error())

    def _format_error(self):
        parts = []

        if self.operation:
            parts.append(f"[{self.operation}]")

        if self.signal_name:
            parts.append(f"'{self.signal_name}'")

        if self.file_path:
            if self.line_number:
                parts.append(f"{self.file_path} line {self.line_number}:")
            else:
                parts.append(f"{self.file_path}:")

        parts.append(self.message)
        error_text = " ".join(parts)

        if self.suggestion:
            error_text += f"\n  Fix: {self.suggestion}"

        return error_text


class ConfigError(RTLModifierError):
    """YAML config validation error."""
    pass


class YAMLParseError(RTLModifierError):
    """YAML syntax error."""
    pass


class ParseError(RTLModifierError):
    """RTL parsing error."""
    pass


class InstanceNotFoundError(RTLModifierError):
    """Target instance not found in file."""
    pass


class PortNotFoundError(RTLModifierError):
    """Port not found in module."""
    pass


class SignalNotFoundError(RTLModifierError):
    """Internal signal not found in module."""
    pass


class SignalConflictError(RTLModifierError):
    """Signal already exists, causing conflict."""
    pass


class GenerateBlockError(RTLModifierError):
    """Instance is inside a generate block (unsupported)."""
    pass


class ConditionalRegionError(RTLModifierError):
    """Instance or insertion point is inside `ifdef region (unsupported)."""
    pass


class ComplexTypeWarning(RTLModifierError):
    """Complex type detected (possible struct/interface)."""
    pass


class DuplicatePortNameError(RTLModifierError):
    """Duplicate port_name across add_feedthrough entries."""
    pass


class MissingSourceRoleError(RTLModifierError):
    """Path has no entry with role: source."""
    pass


class MissingDestinationRoleError(RTLModifierError):
    """Path has no entry with role: destination."""
    pass


class AmbiguousPortDirectionWarning(RTLModifierError):
    """Port direction for signal is ambiguous (not a direct parent port)."""
    pass
