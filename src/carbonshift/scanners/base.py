"""Abstract base for cloud account scanners."""

from abc import ABC, abstractmethod

from carbonshift.core.models import ResourceSpec


class CloudScannerBase(ABC):
    """Interface that all cloud account scanners must implement.

    Scanners discover running infrastructure and return
    ``list[ResourceSpec]`` — the same type produced by the Terraform
    parser, so all downstream code works unchanged.
    """

    @abstractmethod
    def discover_resources(self) -> list[ResourceSpec]:
        """Discover all supported resources in the cloud account."""

    @abstractmethod
    def is_configured(self) -> bool:
        """Whether the required credentials/config are available."""
