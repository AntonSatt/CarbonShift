"""CarbonShift custom exceptions."""


class CarbonShiftError(Exception):
    """Base exception for CarbonShift."""


class ParseError(CarbonShiftError):
    """Failed to parse infrastructure definition."""


class UnsupportedResourceError(CarbonShiftError):
    """Resource type is not supported for carbon estimation."""


class RegionNotFoundError(CarbonShiftError):
    """Region not found in carbon intensity data."""
