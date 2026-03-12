"""
Custom Format Manager — create, load, and apply user-defined file formats.

Supports:
  - Magic bytes, headers, footers
  - Custom metadata fields
  - Chunk-based internal structure
  - Compression (zlib, lz4, rle)
  - Byte transforms (XOR, bit shift, interleave)
  - AES-256 encryption with Argon2 key derivation
  - Checksum validation (CRC32, SHA256)
  - Format versioning
  - Spec document generation
"""

import json
import os
import struct
import zlib
import hashlib
import time

from core.registry import FormatRegistry, CUSTOM_FORMATS_DIR


class CustomFormatManager:
    def __init__(self, registry: FormatRegistry):
        self.registry = registry

    def define_from_yaml(self, ext: str, yaml_path: str):
        """Load format definition from a YAML file."""
        try:
            import yaml
        except ImportError:
            # Fall back to JSON if yaml not available
            with open(yaml_path) as f:
                if yaml_path.endswith('.json'):
                    fmt = json.load(f)
                else:
                    raise ImportError("PyYAML not installed. Use JSON format or: pip install pyyaml")

        if yaml_path.endswith(('.yaml', '.yml')):
            with open(yaml_path) as f:
                fmt = yaml.safe_load(f)
        else:
            with open(yaml_path) as f:
                fmt = json.load(f)

        fmt = self._normalize_format(ext, fmt)
        self.registry.register_custom(ext, fmt)

    def define_quick(self, ext: str, header_hex: str = None, header_size: int = None,
                     footer_hex: str = None, compression: str = "none"):
        """Quick format definition from CLI flags."""
        fmt = {
            "name": ext,
            "version": 1,
            "category": "custom",
            "compressed": compression != "none",
            "custom": True,
            "magic_bytes": header_hex or "",
            "header_size": header_size or "auto",
            "footer_hex": footer_hex or "",
            "compression": compression,
            "transforms": [],
            "metadata_fields": [],
            "chunks": {"enabled": False},
            "encryption": {"method": "none"},
            "checksum": "none",
        }
        fmt = self._normalize_format(ext, fmt)
        self.registry.register_custom(ext, fmt)

    def define_interactive(self, ext: str):
        """Interactive format builder."""
        print(f"\n⚡ FRANKENFILE — Custom Format Builder for .{ext}\n")

        fmt = {
            "name": ext,
            "version": 1,
            "category": "custom",
            "custom": True,
        }

        # Magic bytes
        magic = input("  Magic bytes (hex, e.g. '56 4B 4E 00') [none]: ").strip()
        fmt["magic_bytes"] = magic

        # Header size
        hs = input("  Total header size in bytes [auto]: ").strip()
        fmt["header_size"] = int(hs) if hs else "auto"

        # Footer
        footer = input("  Footer bytes (hex) [none]: ").strip()
        fmt["footer_hex"] = footer

        # Compression
        comp = input("  Compression (none/zlib/lz4/rle) [none]: ").strip() or "none"
        fmt["compression"] = comp
        fmt["compressed"] = comp != "none"

        # Transforms
        fmt["transforms"] = []
        if input("  Add byte transforms? (y/n) [n]: ").strip().lower() == 'y':
            while True:
                print("    Transform types: xor, bit_shift, interleave, reverse, channel_split")
                t = input("    Add transform (or 'done'): ").strip()
                if t == 'done' or not t:
                    break
                if t == 'xor':
                    key = input("      XOR key (hex): ").strip()
                    fmt["transforms"].append({"type": "xor", "key": key})
                elif t == 'bit_shift':
                    shift = int(input("      Shift amount: ").strip())
                    fmt["transforms"].append({"type": "bit_shift", "amount": shift})
                elif t == 'interleave':
                    factor = int(input("      Interleave factor: ").strip())
                    fmt["transforms"].append({"type": "interleave", "factor": factor})
                elif t == 'reverse':
                    fmt["transforms"].append({"type": "reverse"})
                elif t == 'channel_split':
                    channels = int(input("      Number of channels: ").strip())
                    fmt["transforms"].append({"type": "channel_split", "channels": channels})

        # Chunks
        if input("  Enable chunk structure? (y/n) [n]: ").strip().lower() == 'y':
            block_size = int(input("    Block size in bytes [512]: ").strip() or "512")
            label_size = int(input("    Label size in bytes [4]: ").strip() or "4")
            chunk_checksum = input("    Per-chunk checksum (none/crc32) [none]: ").strip() or "none"
            fmt["chunks"] = {
                "enabled": True,
                "block_size": block_size,
                "label_size": label_size,
                "checksum": chunk_checksum,
            }
        else:
            fmt["chunks"] = {"enabled": False}

        # Metadata
        fmt["metadata_fields"] = []
        if input("  Add metadata fields? (y/n) [n]: ").strip().lower() == 'y':
            while True:
                field = input("    Field name (or 'done'): ").strip()
                if field == 'done' or not field:
                    break
                fmt["metadata_fields"].append(field)

        # Encryption
        if input("  Enable encryption? (y/n) [n]: ").strip().lower() == 'y':
            fmt["encryption"] = {
                "method": "aes-256",
                "key_derivation": "argon2",
            }
        else:
            fmt["encryption"] = {"method": "none"}

        # Checksum
        cksum = input("  File checksum (none/crc32/sha256) [none]: ").strip() or "none"
        fmt["checksum"] = cksum

        fmt = self._normalize_format(ext, fmt)
        self.registry.register_custom(ext, fmt)
        print(f"\n✓ Format .{ext} defined and saved!")

    def undefine(self, ext: str):
        self.registry.remove_custom(ext)

    def _normalize_format(self, ext: str, fmt: dict) -> dict:
        """Ensure all required fields exist with defaults."""
        fmt.setdefault("name", ext)
        fmt.setdefault("version", 1)
        fmt.setdefault("category", "custom")
        fmt.setdefault("custom", True)
        fmt.setdefault("magic_bytes", "")
        fmt.setdefault("header_size", "auto")
        fmt.setdefault("footer_hex", "")
        fmt.setdefault("compression", "none")
        fmt.setdefault("compressed", fmt["compression"] != "none")
        fmt.setdefault("transforms", [])
        fmt.setdefault("metadata_fields", [])
        fmt.setdefault("chunks", {"enabled": False})
        fmt.setdefault("encryption", {"method": "none"})
        fmt.setdefault("checksum", "none")
        return fmt

    def generate_spec(self, ext: str, fmt: dict) -> str:
        """Generate a human-readable format specification."""
        lines = []
        lines.append(f"{'═' * 60}")
        lines.append(f"FORMAT SPECIFICATION: .{ext}")
        lines.append(f"{'═' * 60}")
        lines.append(f"")
        lines.append(f"Name:       {fmt.get('name', ext)}")
        lines.append(f"Version:    {fmt.get('version', 1)}")
        lines.append(f"Category:   {fmt.get('category', 'custom')}")
        lines.append(f"Custom:     {fmt.get('custom', False)}")
        lines.append(f"")

        # Header
        lines.append(f"── HEADER ──")
        magic = fmt.get("magic_bytes", "")
        if magic:
            lines.append(f"Magic bytes:  {magic}")
            magic_bytes = bytes.fromhex(magic.replace(" ", ""))
            lines.append(f"              ({magic_bytes})")
        else:
            if not fmt.get("custom"):
                m = fmt.get("magic", b"")
                if m:
                    lines.append(f"Magic bytes:  {m.hex(' ')}")
        hs = fmt.get("header_size", "auto")
        lines.append(f"Header size:  {hs} bytes")
        lines.append(f"")

        # Footer
        footer = fmt.get("footer_hex", "")
        if footer:
            lines.append(f"── FOOTER ──")
            lines.append(f"Footer bytes: {footer}")
            footer_bytes = bytes.fromhex(footer.replace(" ", ""))
            lines.append(f"              ({footer_bytes})")
            lines.append(f"")

        # Compression
        comp = fmt.get("compression", "none")
        lines.append(f"── COMPRESSION ──")
        lines.append(f"Method:       {comp}")
        lines.append(f"")

        # Transforms
        transforms = fmt.get("transforms", [])
        if transforms:
            lines.append(f"── DATA TRANSFORMS (applied in order) ──")
            for i, t in enumerate(transforms):
                ttype = t.get("type", "?")
                if ttype == "xor":
                    lines.append(f"  [{i+1}] XOR with key: {t.get('key', '??')}")
                elif ttype == "bit_shift":
                    lines.append(f"  [{i+1}] Bit shift: {t.get('amount', 0)} positions")
                elif ttype == "interleave":
                    lines.append(f"  [{i+1}] Interleave factor: {t.get('factor', 2)}")
                elif ttype == "reverse":
                    lines.append(f"  [{i+1}] Byte reversal")
                elif ttype == "channel_split":
                    lines.append(f"  [{i+1}] Channel split: {t.get('channels', 2)} channels")
                else:
                    lines.append(f"  [{i+1}] {ttype}: {t}")
            lines.append(f"")

        # Chunks
        chunks = fmt.get("chunks", {})
        if chunks.get("enabled"):
            lines.append(f"── CHUNK STRUCTURE ──")
            lines.append(f"Block size:   {chunks.get('block_size', 512)} bytes")
            lines.append(f"Label size:   {chunks.get('label_size', 4)} bytes")
            lines.append(f"Checksum:     {chunks.get('checksum', 'none')}")
            lines.append(f"")
            lines.append(f"Chunk layout:")
            ls = chunks.get('label_size', 4)
            bs = chunks.get('block_size', 512)
            lines.append(f"  Offset  Size     Field")
            lines.append(f"  0x00    {ls}B       Chunk label")
            lines.append(f"  0x{ls:02X}    4B       Data length")
            if chunks.get("checksum") != "none":
                lines.append(f"  0x{ls+4:02X}    4B       CRC32 checksum")
                lines.append(f"  0x{ls+8:02X}    {bs}B     Data block")
            else:
                lines.append(f"  0x{ls+4:02X}    {bs}B     Data block")
            lines.append(f"")

        # Metadata
        meta_fields = fmt.get("metadata_fields", [])
        if meta_fields:
            lines.append(f"── METADATA FIELDS ──")
            for field in meta_fields:
                lines.append(f"  - {field}")
            lines.append(f"")

        # Encryption
        enc = fmt.get("encryption", {})
        if enc.get("method", "none") != "none":
            lines.append(f"── ENCRYPTION ──")
            lines.append(f"Method:         {enc.get('method', '?')}")
            lines.append(f"Key derivation: {enc.get('key_derivation', '?')}")
            lines.append(f"")

        # Checksum
        cksum = fmt.get("checksum", "none")
        if cksum != "none":
            lines.append(f"── FILE INTEGRITY ──")
            lines.append(f"Checksum:     {cksum}")
            lines.append(f"Location:     Appended to footer")
            lines.append(f"")

        lines.append(f"── BYTE LAYOUT ──")
        lines.append(f"  [Magic Bytes]")
        if meta_fields:
            lines.append(f"  [Metadata (JSON, length-prefixed)]")
        if enc.get("method", "none") != "none":
            lines.append(f"  [Encryption salt (16 bytes)]")
            lines.append(f"  [Encryption nonce (16 bytes)]")
        if chunks.get("enabled"):
            lines.append(f"  [Chunk 0: label + length + checksum? + data]")
            lines.append(f"  [Chunk 1: ...]")
            lines.append(f"  [...]")
        else:
            lines.append(f"  [Payload data]")
        if footer:
            lines.append(f"  [Footer bytes]")
        if cksum != "none":
            lines.append(f"  [{cksum.upper()} checksum]")
        lines.append(f"")

        lines.append(f"{'═' * 60}")
        lines.append(f"Generated by FRANKENFILE")
        lines.append(f"{'═' * 60}")

        return "\n".join(lines)
