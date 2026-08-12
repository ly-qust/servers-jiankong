from __future__ import annotations

from pathlib import PurePosixPath
from typing import Protocol

VIRTUAL_FILESYSTEMS = frozenset(
    {
        "anon_inodefs",
        "autofs",
        "bpf",
        "cgroup",
        "cgroup2",
        "configfs",
        "debugfs",
        "devpts",
        "devtmpfs",
        "efivarfs",
        "fusectl",
        "fuse.vmware-vmblock",
        "hugetlbfs",
        "mqueue",
        "nsfs",
        "overlay",
        "proc",
        "pstore",
        "ramfs",
        "rpc_pipefs",
        "securityfs",
        "squashfs",
        "sysfs",
        "tmpfs",
        "tracefs",
    }
)

VIRTUAL_MOUNT_PREFIXES = (
    "/proc",
    "/sys",
    "/dev",
    "/snap",
    "/var/lib/docker/overlay2",
)


class PartitionLike(Protocol):
    device: str
    mountpoint: str
    fstype: str


def is_virtual_partition(partition: PartitionLike) -> bool:
    filesystem = (partition.fstype or "").lower()
    if not partition.device or filesystem in VIRTUAL_FILESYSTEMS:
        return True

    mountpoint = partition.mountpoint.replace("\\", "/")
    if mountpoint.startswith("/"):
        path = PurePosixPath(mountpoint)
        for prefix in VIRTUAL_MOUNT_PREFIXES:
            prefix_path = PurePosixPath(prefix)
            if path == prefix_path or prefix_path in path.parents:
                return True
    return False


def filter_real_partitions(partitions: list[PartitionLike]) -> list[PartitionLike]:
    result: list[PartitionLike] = []
    seen_mounts: set[str] = set()
    seen_devices: set[str] = set()
    ordered = sorted(
        partitions,
        key=lambda item: (
            len(PurePosixPath(item.mountpoint.replace("\\", "/")).parts),
            item.mountpoint,
        ),
    )
    for partition in ordered:
        device = partition.device.casefold()
        if (
            is_virtual_partition(partition)
            or partition.mountpoint in seen_mounts
            or device in seen_devices
        ):
            continue
        seen_mounts.add(partition.mountpoint)
        seen_devices.add(device)
        result.append(partition)
    return result
