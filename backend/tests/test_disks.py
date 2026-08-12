from types import SimpleNamespace

from app.collector.disks import filter_real_partitions, is_virtual_partition


def partition(device: str, mountpoint: str, fstype: str):
    return SimpleNamespace(
        device=device, mountpoint=mountpoint, fstype=fstype, opts="rw"
    )


def test_virtual_filesystems_and_mounts_are_filtered():
    values = [
        partition("proc", "/proc", "proc"),
        partition("tmpfs", "/run", "tmpfs"),
        partition("sysfs", "/sys/kernel", "sysfs"),
        partition("/dev/sda2", "/", "ext4"),
        partition("/dev/sda3", "/srv", "xfs"),
    ]
    filtered = filter_real_partitions(values)
    assert [item.mountpoint for item in filtered] == ["/", "/srv"]


def test_empty_device_is_not_reported_as_real_disk():
    assert is_virtual_partition(partition("", "/mystery", "ext4"))


def test_windows_drive_is_retained_for_development_tests():
    assert not is_virtual_partition(partition("C:\\", "C:\\", "NTFS"))


def test_duplicate_bind_mounts_for_same_device_are_collapsed():
    values = [
        partition("/dev/sda2", "/var/lib/server-monitor", "ext4"),
        partition("/dev/sda2", "/tmp", "ext4"),
        partition("/dev/sda2", "/", "ext4"),
        partition("/dev/sdb1", "/data", "xfs"),
    ]

    filtered = filter_real_partitions(values)

    assert [(item.device, item.mountpoint) for item in filtered] == [
        ("/dev/sda2", "/"),
        ("/dev/sdb1", "/data"),
    ]


def test_vmware_shared_folder_control_mount_is_virtual():
    assert is_virtual_partition(
        partition("vmware-vmblock", "/run/vmblock-fuse", "fuse.vmware-vmblock")
    )
