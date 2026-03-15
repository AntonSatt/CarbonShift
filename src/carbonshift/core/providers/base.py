"""Abstract base for cloud providers."""

from abc import ABC, abstractmethod
from typing import Any

from carbonshift.core.data.instance_types import InstanceSpec
from carbonshift.core.models import ResourceSpec


class CloudProviderBase(ABC):
    """Interface that all cloud providers must implement."""

    @abstractmethod
    def get_regions(self) -> list[str]:
        """Return all regions with carbon intensity data."""

    @abstractmethod
    def get_carbon_intensity(self, region: str) -> float:
        """Return grid carbon intensity (gCO2e/kWh) for a region."""

    @abstractmethod
    def get_instance_spec(self, instance_type: str) -> InstanceSpec | None:
        """Return hardware spec for an instance type, or None if unknown."""

    @abstractmethod
    def map_terraform_resource(
        self, tf_resource_type: str, tf_resource_config: dict[str, Any]
    ) -> ResourceSpec | None:
        """Map a Terraform resource to a CarbonShift ResourceSpec.

        Returns None if the resource type is not supported.
        """
