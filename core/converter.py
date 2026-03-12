"""
Converter — the core byte surgery engine.
Strips input format, optionally embeds recovery data,
applies transforms for custom formats, wraps in output format.
"""

import json
import struct
import time
import hashlib

from core.registry import FormatRegistry
from core.recovery import embed_recovery, extract_recovery, RecoveryStack
from core.transforms import TransformEngine, CompressionEngine, EncryptionEngine, ChecksumEngine


class Converter:
    def __init__(self, registry: FormatRegistry):
        self.registry = registry

    def convert(self, input_path: str, output_path: str,
                in_ext: str, out_ext: str,
                embed_recovery_flag: bool = False,
                recover_to: str = None,
                password: str = None) -> dict:
        """
        The main conversion pipeline:
        1. Read input
        2. Strip input format headers
        3. Handle recovery (embed or extract)
        4. Handle custom format transforms (reverse on input, apply on output)
        5. Apply output format headers
        6. Write output
        """
        with open(input_path, "rb") as f:
            raw_data = f.read()

        bytes_in = len(raw_data)
        in_fmt = self.registry.get_format(in_ext)
        out_fmt = self.registry.get_format(out_ext)

        # ── Step 1: Strip input format ──
        strip_metadata = {}
        if in_fmt:
            if in_fmt.get("custom"):
                payload = self._strip_custom(raw_data, in_fmt, password)
                strip_metadata = {"custom": True, "format_name": in_fmt.get("name", in_ext)}
            else:
                strip_func = in_fmt.get("strip")
                if strip_func:
                    payload, strip_metadata = strip_func(raw_data)
                else:
                    payload = raw_data
        else:
            # Unknown format — treat entire file as raw payload
            payload = raw_data
            strip_metadata = {"header_size": 0, "unknown_format": True}

        raw_payload = payload  # Save for --preserve-raw

        # ── Step 2: Recovery handling ──
        recovery_embedded = False
        recovery_size = 0
        skip_apply = False

        if recover_to:
            # Try to recover to a specific format by digging into the stack
            payload, skip_apply = self._recover_to_format(payload, recover_to)
        elif embed_recovery_flag:
            # Check if there's an existing recovery stack
            existing_stack, clean_payload = extract_recovery(payload)

            if existing_stack.frames:
                # There's already a stack — we need to preserve it
                # Re-embed the existing stack + add our new frame
                recovery_data = embed_recovery(payload, in_ext, strip_metadata)
            else:
                recovery_data = embed_recovery(payload, in_ext, strip_metadata)

            payload = recovery_data
            recovery_embedded = True
            recovery_size = len(recovery_data) - len(raw_payload)

        # ── Step 3: Apply output format ──
        if skip_apply:
            # Recovery fully reconstructed the file — don't re-apply format
            output_data = payload
        elif out_fmt:
            if out_fmt.get("custom"):
                output_data = self._apply_custom(payload, out_fmt, password)
            else:
                apply_func = out_fmt.get("apply")
                if apply_func:
                    output_data = apply_func(payload)
                else:
                    output_data = payload
        else:
            # Unknown output format — just write raw payload
            output_data = payload

        # ── Step 4: Write output ──
        with open(output_path, "wb") as f:
            f.write(output_data)

        return {
            "status": "Done",
            "bytes_in": bytes_in,
            "bytes_out": len(output_data),
            "raw_payload": raw_payload,
            "recovery_embedded": recovery_embedded,
            "recovery_size": recovery_size,
        }

    def _strip_custom(self, data: bytes, fmt: dict, password: str = None) -> bytes:
        """Strip a custom format: magic, metadata, encryption, chunks, compression, transforms."""
        pos = 0

        # Strip magic bytes
        magic_hex = fmt.get("magic_bytes", "")
        if magic_hex:
            magic = bytes.fromhex(magic_hex.replace(" ", ""))
            if data[:len(magic)] == magic:
                pos = len(magic)

        payload = data[pos:]

        # Strip metadata if format has metadata fields
        meta_fields = fmt.get("metadata_fields", [])
        if meta_fields and len(payload) >= 4:
            meta_len = struct.unpack_from("<I", payload, 0)[0]
            if meta_len < len(payload):
                # Skip past the metadata JSON
                payload = payload[4 + meta_len:]

        # Strip footer
        footer_hex = fmt.get("footer_hex", "")
        if footer_hex:
            footer = bytes.fromhex(footer_hex.replace(" ", ""))
            # Check for checksum before footer
            cksum_method = fmt.get("checksum", "none")
            cksum_size = ChecksumEngine.checksum_size(cksum_method)
            if cksum_size > 0 and payload[-(len(footer) + cksum_size):-cksum_size] == footer:
                payload = payload[:-(len(footer) + cksum_size)]
            elif payload[-len(footer):] == footer:
                payload = payload[:-len(footer)]

        # Strip file-level checksum (if no footer)
        if not footer_hex:
            cksum_method = fmt.get("checksum", "none")
            cksum_size = ChecksumEngine.checksum_size(cksum_method)
            if cksum_size > 0:
                payload = payload[:-cksum_size]

        # Decrypt
        enc = fmt.get("encryption", {})
        if enc.get("method", "none") != "none":
            if not password:
                raise ValueError(f"Format .{fmt['name']} requires a password (use --password)")
            payload = EncryptionEngine.decrypt(payload, password)

        # Decompress
        comp = fmt.get("compression", "none")
        if comp != "none":
            payload = CompressionEngine.decompress(payload, comp)

        # Dechunk
        chunks = fmt.get("chunks", {})
        if chunks.get("enabled"):
            payload = self._dechunk(payload, chunks)

        # Reverse transforms
        transforms = fmt.get("transforms", [])
        if transforms:
            payload = TransformEngine.reverse_transforms(payload, transforms)

        return payload

    def _apply_custom(self, data: bytes, fmt: dict, password: str = None) -> bytes:
        """Apply a custom format: transforms, chunks, compression, encryption, magic, metadata, footer, checksum."""
        payload = data

        # Apply transforms
        transforms = fmt.get("transforms", [])
        if transforms:
            payload = TransformEngine.apply_transforms(payload, transforms)

        # Chunk the data
        chunks = fmt.get("chunks", {})
        if chunks.get("enabled"):
            payload = self._chunk(payload, chunks)

        # Compress
        comp = fmt.get("compression", "none")
        if comp != "none":
            payload = CompressionEngine.compress(payload, comp)

        # Encrypt
        enc = fmt.get("encryption", {})
        if enc.get("method", "none") != "none":
            if not password:
                raise ValueError(f"Format .{fmt['name']} requires a password (use --password)")
            payload = EncryptionEngine.encrypt(payload, password)

        # Build metadata section
        meta_section = b''
        meta_fields = fmt.get("metadata_fields", [])
        if meta_fields:
            metadata = {}
            for field in meta_fields:
                if field == "author":
                    metadata["author"] = "frankenfile"
                elif field == "created":
                    metadata["created"] = time.strftime("%Y-%m-%dT%H:%M:%SZ")
                elif field == "description":
                    metadata["description"] = f"Generated by FRANKENFILE"
                else:
                    metadata[field] = ""
            meta_json = json.dumps(metadata, separators=(',', ':')).encode('utf-8')
            meta_section = struct.pack("<I", len(meta_json)) + meta_json

        # Build magic bytes
        magic = b''
        magic_hex = fmt.get("magic_bytes", "")
        if magic_hex:
            magic = bytes.fromhex(magic_hex.replace(" ", ""))

        # Build footer
        footer = b''
        footer_hex = fmt.get("footer_hex", "")
        if footer_hex:
            footer = bytes.fromhex(footer_hex.replace(" ", ""))

        # Assemble
        assembled = magic + meta_section + payload + footer

        # Compute and append checksum
        cksum_method = fmt.get("checksum", "none")
        if cksum_method != "none":
            cksum = ChecksumEngine.compute(assembled, cksum_method)
            assembled = assembled + cksum

        return assembled

    def _chunk(self, data: bytes, chunk_config: dict) -> bytes:
        """Split data into chunks with labels and optional checksums."""
        block_size = chunk_config.get("block_size", 512)
        label_size = chunk_config.get("label_size", 4)
        cksum_type = chunk_config.get("checksum", "none")

        result = bytearray()
        chunk_num = 0

        for i in range(0, len(data), block_size):
            block = data[i:i + block_size]

            # Generate label
            label = f"C{chunk_num:03d}".encode('utf-8')[:label_size].ljust(label_size, b'\x00')

            # Data length
            length = struct.pack("<I", len(block))

            chunk_data = label + length
            if cksum_type != "none":
                cksum = ChecksumEngine.compute(block, cksum_type)
                chunk_data += cksum
            chunk_data += block

            result.extend(chunk_data)
            chunk_num += 1

        return bytes(result)

    def _dechunk(self, data: bytes, chunk_config: dict) -> bytes:
        """Reconstruct data from chunks."""
        label_size = chunk_config.get("label_size", 4)
        cksum_type = chunk_config.get("checksum", "none")
        cksum_size = ChecksumEngine.checksum_size(cksum_type)

        result = bytearray()
        pos = 0

        while pos < len(data):
            # Skip label
            pos += label_size

            if pos + 4 > len(data):
                break

            # Read length
            block_len = struct.unpack_from("<I", data, pos)[0]
            pos += 4

            # Skip checksum
            pos += cksum_size

            # Read block
            if pos + block_len > len(data):
                block_len = len(data) - pos
            result.extend(data[pos:pos + block_len])
            pos += block_len

        return bytes(result)

    def _recover_to_format(self, payload: bytes, target_ext: str) -> tuple[bytes, bool]:
        """Dig into the recovery stack to recover to a specific format.
        Returns (data, was_recovered). If recovered, data is the fully
        reconstructed file and should NOT go through the normal apply step."""
        target_ext = target_ext.upper()
        stack, clean = extract_recovery(payload)

        if not stack.frames:
            print(f"  No recovery stack found — doing normal conversion")
            return payload, False

        idx = stack.find_format(target_ext)
        if idx is None:
            print(f"  Format .{target_ext} not found in recovery stack — doing normal conversion")
            return payload, False

        # Pop frames down to the target
        frame = stack.frames[idx]
        print(f"  Recovering through {idx + 1} frame(s) to .{target_ext}")

        # If the frame stored the original header bytes, reconstruct exactly
        header_hex = frame.get("header_bytes")
        if header_hex:
            try:
                original_header = bytes.fromhex(header_hex)
                print(f"  Restoring original {len(original_header)}-byte header")
                return original_header + clean, True
            except (ValueError, TypeError):
                pass

        # If we have a header_size but no stored bytes, we know
        # the format but can't perfectly reconstruct — fall through
        # to normal apply
        print(f"  No stored header bytes — falling back to format apply")
        return clean, False