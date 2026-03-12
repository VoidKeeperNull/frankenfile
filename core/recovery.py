"""
Recovery Stack — embeds format reconstruction metadata into converted files.
Uses a magic signature + stack of recovery frames.

Frame layout:
  [FRNK] [version: 1 byte] [format_ext: 8 bytes padded] [metadata_len: 4 bytes] [metadata_json]

The stack is prepended to the payload, so the most recent frame is first.
"""

import struct
import json

MAGIC = b'FRNK'
VERSION = 1


class RecoveryFrame:
    def __init__(self, format_ext: str, metadata: dict):
        self.format_ext = format_ext.upper()
        self.metadata = metadata

    def serialize(self) -> bytes:
        meta_json = json.dumps(self.metadata, separators=(',', ':')).encode('utf-8')
        ext_padded = self.format_ext.encode('utf-8').ljust(8, b'\x00')
        return (MAGIC +
                struct.pack("B", VERSION) +
                ext_padded +
                struct.pack("<I", len(meta_json)) +
                meta_json)

    @staticmethod
    def deserialize(data: bytes) -> tuple['RecoveryFrame | None', int]:
        """Try to read a frame from the start of data. Returns (frame, bytes_consumed) or (None, 0)."""
        if len(data) < 17 or data[:4] != MAGIC:
            return None, 0

        version = data[4]
        if version != VERSION:
            return None, 0

        ext = data[5:13].rstrip(b'\x00').decode('utf-8')
        meta_len = struct.unpack_from("<I", data, 13)[0]

        if len(data) < 17 + meta_len:
            return None, 0

        meta_json = data[17:17 + meta_len]
        try:
            metadata = json.loads(meta_json)
        except json.JSONDecodeError:
            return None, 0

        frame = RecoveryFrame(ext, metadata)
        return frame, 17 + meta_len


class RecoveryStack:
    def __init__(self):
        self.frames = []

    def push(self, format_ext: str, metadata: dict):
        self.frames.append({
            "format": format_ext.upper(),
            **metadata
        })

    def serialize_all(self) -> bytes:
        """Serialize the entire stack into bytes to prepend to payload."""
        result = b''
        for frame_data in self.frames:
            fmt = frame_data.pop("format", "RAW") if "format" in frame_data else "RAW"
            frame = RecoveryFrame(fmt, frame_data)
            result += frame.serialize()
            frame_data["format"] = fmt  # restore
        return result

    @staticmethod
    def scan(data: bytes) -> 'RecoveryStack':
        """Scan data for recovery frames at the start."""
        stack = RecoveryStack()
        pos = 0

        while pos < len(data):
            frame, consumed = RecoveryFrame.deserialize(data[pos:])
            if frame is None:
                break
            stack.frames.append({
                "format": frame.format_ext,
                **frame.metadata
            })
            pos += consumed

        stack._data_offset = pos
        return stack

    @property
    def data_offset(self) -> int:
        return getattr(self, '_data_offset', 0)

    def peek_top(self) -> dict | None:
        return self.frames[0] if self.frames else None

    def find_format(self, ext: str) -> int | None:
        """Find the index of a specific format in the stack."""
        ext = ext.upper()
        for i, frame in enumerate(self.frames):
            if frame.get("format") == ext:
                return i
        return None


def embed_recovery(payload: bytes, format_ext: str, strip_metadata: dict) -> bytes:
    """Prepend a recovery frame to the payload."""
    frame = RecoveryFrame(format_ext, strip_metadata)
    return frame.serialize() + payload


def extract_recovery(data: bytes) -> tuple[RecoveryStack, bytes]:
    """Extract recovery stack and return (stack, clean_payload)."""
    stack = RecoveryStack.scan(data)
    clean = data[stack.data_offset:]
    return stack, clean
