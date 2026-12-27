"""Abstract base for cloud providers."""

from abc import ABC, abstractmethod
from typing import Any

from carbonshift.core.models import ResourceSpec


class CloudProviderBase(ABC):
    """Interface that all cloud providers must implement."""

    @abstractmethod
    def map_terraform_resource(
        self, tf_resource_type: str, tf_resource_config: dict[str, Any]
    ) -> ResourceSpec | None:
        """Map a Terraform resource to a CarbonShift ResourceSpec.

        Returns None if the resource type is not supported.
        """
