"""AWS instance type specifications.

Maps instance type names to their vCPU count, memory, and GPU info.
This is a starter set of common instance types. Extend as needed.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class InstanceSpec:
    """Hardware specification for a cloud instance type."""

    vcpus: int
    memory_gb: float
    gpu_count: int = 0
    gpu_type: str | None = None


AWS_INSTANCE_TYPES: dict[str, InstanceSpec] = {
    # T3 — burstable general purpose
    "t3.nano": InstanceSpec(vcpus=2, memory_gb=0.5),
    "t3.micro": InstanceSpec(vcpus=2, memory_gb=1.0),
    "t3.small": InstanceSpec(vcpus=2, memory_gb=2.0),
    "t3.medium": InstanceSpec(vcpus=2, memory_gb=4.0),
    "t3.large": InstanceSpec(vcpus=2, memory_gb=8.0),
    "t3.xlarge": InstanceSpec(vcpus=4, memory_gb=16.0),
    "t3.2xlarge": InstanceSpec(vcpus=8, memory_gb=32.0),
    # M5 — general purpose
    "m5.large": InstanceSpec(vcpus=2, memory_gb=8.0),
    "m5.xlarge": InstanceSpec(vcpus=4, memory_gb=16.0),
    "m5.2xlarge": InstanceSpec(vcpus=8, memory_gb=32.0),
    "m5.4xlarge": InstanceSpec(vcpus=16, memory_gb=64.0),
    "m5.8xlarge": InstanceSpec(vcpus=32, memory_gb=128.0),
    "m5.12xlarge": InstanceSpec(vcpus=48, memory_gb=192.0),
    "m5.16xlarge": InstanceSpec(vcpus=64, memory_gb=256.0),
    "m5.24xlarge": InstanceSpec(vcpus=96, memory_gb=384.0),
    # M6i — general purpose (newer)
    "m6i.large": InstanceSpec(vcpus=2, memory_gb=8.0),
    "m6i.xlarge": InstanceSpec(vcpus=4, memory_gb=16.0),
    "m6i.2xlarge": InstanceSpec(vcpus=8, memory_gb=32.0),
    "m6i.4xlarge": InstanceSpec(vcpus=16, memory_gb=64.0),
    # C5 — compute optimized
    "c5.large": InstanceSpec(vcpus=2, memory_gb=4.0),
    "c5.xlarge": InstanceSpec(vcpus=4, memory_gb=8.0),
    "c5.2xlarge": InstanceSpec(vcpus=8, memory_gb=16.0),
    "c5.4xlarge": InstanceSpec(vcpus=16, memory_gb=32.0),
    "c5.9xlarge": InstanceSpec(vcpus=36, memory_gb=72.0),
    "c5.18xlarge": InstanceSpec(vcpus=72, memory_gb=144.0),
    # R5 — memory optimized
    "r5.large": InstanceSpec(vcpus=2, memory_gb=16.0),
    "r5.xlarge": InstanceSpec(vcpus=4, memory_gb=32.0),
    "r5.2xlarge": InstanceSpec(vcpus=8, memory_gb=64.0),
    "r5.4xlarge": InstanceSpec(vcpus=16, memory_gb=128.0),
    # T2 — older burstable
    "t2.micro": InstanceSpec(vcpus=1, memory_gb=1.0),
    "t2.small": InstanceSpec(vcpus=1, memory_gb=2.0),
    "t2.medium": InstanceSpec(vcpus=2, memory_gb=4.0),
    "t2.large": InstanceSpec(vcpus=2, memory_gb=8.0),
    # GPU instances
    "p3.2xlarge": InstanceSpec(vcpus=8, memory_gb=61.0, gpu_count=1, gpu_type="nvidia-v100"),
    "p3.8xlarge": InstanceSpec(vcpus=32, memory_gb=244.0, gpu_count=4, gpu_type="nvidia-v100"),
    "p3.16xlarge": InstanceSpec(vcpus=64, memory_gb=488.0, gpu_count=8, gpu_type="nvidia-v100"),
    "g4dn.xlarge": InstanceSpec(vcpus=4, memory_gb=16.0, gpu_count=1, gpu_type="nvidia-t4"),
    "g4dn.2xlarge": InstanceSpec(vcpus=8, memory_gb=32.0, gpu_count=1, gpu_type="nvidia-t4"),
    "g5.xlarge": InstanceSpec(vcpus=4, memory_gb=16.0, gpu_count=1, gpu_type="nvidia-a10g"),
    "g5.2xlarge": InstanceSpec(vcpus=8, memory_gb=32.0, gpu_count=1, gpu_type="nvidia-a10g"),
    "p4d.24xlarge": InstanceSpec(vcpus=96, memory_gb=1152.0, gpu_count=8, gpu_type="nvidia-a100"),
    # ElastiCache — cache.* types (mapped to approximate hardware specs)
    "cache.t3.micro": InstanceSpec(vcpus=2, memory_gb=0.5),
    "cache.t3.small": InstanceSpec(vcpus=2, memory_gb=1.37),
    "cache.t3.medium": InstanceSpec(vcpus=2, memory_gb=3.09),
    "cache.m5.large": InstanceSpec(vcpus=2, memory_gb=6.38),
    "cache.m5.xlarge": InstanceSpec(vcpus=4, memory_gb=12.93),
    "cache.m5.2xlarge": InstanceSpec(vcpus=8, memory_gb=26.04),
    "cache.m5.4xlarge": InstanceSpec(vcpus=16, memory_gb=52.26),
    "cache.m5.12xlarge": InstanceSpec(vcpus=48, memory_gb=157.12),
    "cache.r5.large": InstanceSpec(vcpus=2, memory_gb=13.07),
    "cache.r5.xlarge": InstanceSpec(vcpus=4, memory_gb=26.32),
    "cache.r5.2xlarge": InstanceSpec(vcpus=8, memory_gb=52.82),
    "cache.r5.4xlarge": InstanceSpec(vcpus=16, memory_gb=105.81),
    "cache.r6g.large": InstanceSpec(vcpus=2, memory_gb=13.07),
    "cache.r6g.xlarge": InstanceSpec(vcpus=4, memory_gb=26.32),
    "cache.r6g.2xlarge": InstanceSpec(vcpus=8, memory_gb=52.82),
}
