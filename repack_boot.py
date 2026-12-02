#!/usr/bin/env python3
"""Repack an Android Boot Image v4 (ramdisk_size=0) with a newly built GKI Image."""

from __future__ import annotations

import argparse
import pathlib
import struct
import sys

BOOT_MAGIC = b"ANDROID!"
PAGE_SIZE = 4096
HDR_V4_SIZE = 1584


def align_up(value: int, align: int = PAGE_SIZE) -> int:
    return ((value + align - 1) // align) * align


def repack_boot_v4(stock_boot: pathlib.Path, kernel_image: pathlib.Path, output_boot: pathlib.Path) -> None:
    boot_data = stock_boot.read_bytes()
    if len(boot_data) < PAGE_SIZE or boot_data[:8] != BOOT_MAGIC:
        sys.exit(f"ERROR: {stock_boot} is not a valid Android boot image")

    magic, old_ksize, rsize, osver, hsize = struct.unpack("<8s4I", boot_data[:24])
    reserved = struct.unpack("<4I", boot_data[24:40])
    hver = struct.unpack("<I", boot_data[40:44])[0]
    cmdline = boot_data[44:44 + 1536]
    sigsize = struct.unpack("<I", boot_data[1580:1584])[0]

    if hver != 4 or hsize != HDR_V4_SIZE:
        sys.exit(f"ERROR: Expected boot header v4 (size {HDR_V4_SIZE}), got v{hver} (size {hsize})")
    if rsize != 0:
        sys.exit(f"ERROR: Expected ramdisk_size=0 (GKI boot without ramdisk), got {rsize}")

    new_kernel = kernel_image.read_bytes()
    if len(new_kernel) < 64 or new_kernel[56:60] != b"ARMd":
        sys.exit(f"ERROR: {kernel_image} does not look like an ARM64 Linux Image")

    new_hdr = struct.pack(
        "<8s4I4II1536sI",
        magic,
        len(new_kernel),
        0,
        osver,
        hsize,
        *reserved,
        hver,
        cmdline,
        0,  # signature_size = 0 (unsigned for unlocked bootloader)
    )
    assert len(new_hdr) == HDR_V4_SIZE

    hdr_page = new_hdr + b"\x00" * (PAGE_SIZE - len(new_hdr))
    kernel_pad = b"\x00" * (align_up(len(new_kernel)) - len(new_kernel))

    output_boot.write_bytes(hdr_page + new_kernel + kernel_pad)
    print(f"Repacked {output_boot} ({output_boot.stat().st_size} bytes):")
    print(f"  old kernel_size = {old_ksize} -> new kernel_size = {len(new_kernel)}")
    print(f"  header_version  = v{hver}, os_version = {hex(osver)}, ramdisk_size = 0")


def main() -> None:
    parser = argparse.ArgumentParser(description="Repack OnePlus 13R boot.img (v4) with built GKI Image.")
    parser.add_argument("--boot", default="boot.img", help="Path to stock boot.img (default: boot.img)")
    parser.add_argument("--image", default="Image", help="Path to built kernel Image (default: Image)")
    parser.add_argument("--out", default="new-boot.img", help="Output boot image path (default: new-boot.img)")
    args = parser.parse_args()
    repack_boot_v4(pathlib.Path(args.boot), pathlib.Path(args.image), pathlib.Path(args.out))


if __name__ == "__main__":
    main()
