"""Eight-Arm Ramen Rush: the octopus works every station at once.

One square illustration ships with this repo. The program below is the
courier, not the cook: it checks the picture against the bounty gate
(square, 1024x1024, JPEG, under the size cap) and copies it to the
output slot byte for byte, then reads the copy back to prove the
handoff did not corrupt a single byte of the kitchen scene.
"""

import hashlib
import os
import shutil
from pathlib import Path

PICTURE = Path(__file__).resolve().parent / "entry.jpg"
EXPECTED_SIDE = 1024
MIN_BYTES = 300_000
MAX_BYTES = 600_000


def jpeg_dimensions(blob: bytes) -> tuple[int, int]:
    """Walk JPEG segments until the start-of-frame marker names the size."""
    if blob[:2] != b"\xff\xd8":
        raise AssertionError("entry.jpg does not start with the JPEG SOI marker")
    if blob[-2:] != b"\xff\xd9":
        raise AssertionError("entry.jpg does not end with the JPEG EOI marker")
    cursor = 2
    while cursor + 4 <= len(blob):
        if blob[cursor] != 0xFF:
            raise AssertionError(f"segment at {cursor} lost its 0xFF prefix")
        marker_at = cursor + 1
        while marker_at < len(blob) and blob[marker_at] == 0xFF:
            marker_at += 1  # 0xFF fill bytes pad some encoders' output
        if marker_at >= len(blob):
            raise AssertionError("truncated JPEG marker")
        marker = blob[marker_at]
        if marker in (0xC0, 0xC1, 0xC2):  # SOF0/SOF1/SOF2 carry the frame size
            height = int.from_bytes(blob[marker_at + 4 : marker_at + 6], "big")
            width = int.from_bytes(blob[marker_at + 6 : marker_at + 8], "big")
            return width, height
        if marker == 0xDA:  # scan data began before any frame header
            break
        if marker == 0x01 or 0xD0 <= marker <= 0xD9:  # standalone, no payload
            cursor = marker_at + 1
            continue
        seg_len = int.from_bytes(blob[marker_at + 1 : marker_at + 3], "big")
        if seg_len < 2 or marker_at + 1 + seg_len > len(blob):
            raise AssertionError("JPEG segment length overruns the file")
        cursor = marker_at + 1 + seg_len
    raise AssertionError("no start-of-frame marker found in entry.jpg")


def main() -> None:
    blob = PICTURE.read_bytes()
    # The gate wants a whole square picture, not a thumbnail of one.
    assert MIN_BYTES <= len(blob) <= MAX_BYTES, f"picture is {len(blob)} bytes"
    width, height = jpeg_dimensions(blob)
    assert width == height == EXPECTED_SIDE, f"picture is {width}x{height}"
    # A real kitchen scene is busy: sampled bytes across the file must
    # vary widely, so a blank or solid-colour placeholder cannot pass
    # the size and dimension guards by accident.
    sampled = blob[::997]
    assert len(set(sampled)) > 64, "picture looks blank or solid"
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    out_dir.mkdir(parents=True, exist_ok=True)
    destination = out_dir / "entry.png"
    shutil.copyfile(PICTURE, destination)
    # Read the copy back: the judges must see exactly the bytes checked.
    delivered = destination.read_bytes()
    assert len(delivered) == len(blob), "copied picture changed size"
    assert hashlib.sha256(delivered).hexdigest() == hashlib.sha256(blob).hexdigest()


if __name__ == "__main__":
    main()
