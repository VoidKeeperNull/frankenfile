"""
Transform Engine — applies and reverses byte-level transforms.
Used by custom formats for obfuscation and data manipulation.
"""

import zlib
import struct
import hashlib


class TransformEngine:
    """Applies a chain of transforms to data, and can reverse them."""

    @staticmethod
    def apply_transforms(data: bytes, transforms: list[dict]) -> bytes:
        """Apply transforms in order."""
        for t in transforms:
            data = TransformEngine._apply_one(data, t)
        return data

    @staticmethod
    def reverse_transforms(data: bytes, transforms: list[dict]) -> bytes:
        """Reverse transforms in reverse order."""
        for t in reversed(transforms):
            data = TransformEngine._reverse_one(data, t)
        return data

    @staticmethod
    def _apply_one(data: bytes, transform: dict) -> bytes:
        t = transform.get("type")
        if t == "xor":
            return TransformEngine._xor(data, transform["key"])
        elif t == "bit_shift":
            return TransformEngine._bit_shift(data, transform["amount"])
        elif t == "interleave":
            return TransformEngine._interleave(data, transform.get("factor", 2))
        elif t == "reverse":
            return data[::-1]
        elif t == "channel_split":
            return TransformEngine._channel_split(data, transform.get("channels", 2))
        return data

    @staticmethod
    def _reverse_one(data: bytes, transform: dict) -> bytes:
        t = transform.get("type")
        if t == "xor":
            return TransformEngine._xor(data, transform["key"])  # XOR is its own inverse
        elif t == "bit_shift":
            return TransformEngine._bit_unshift(data, transform["amount"])
        elif t == "interleave":
            return TransformEngine._deinterleave(data, transform.get("factor", 2))
        elif t == "reverse":
            return data[::-1]
        elif t == "channel_split":
            return TransformEngine._channel_merge(data, transform.get("channels", 2))
        return data

    @staticmethod
    def _xor(data: bytes, key_hex: str) -> bytes:
        key = bytes.fromhex(key_hex.replace(" ", ""))
        if not key:
            return data
        result = bytearray(len(data))
        for i in range(len(data)):
            result[i] = data[i] ^ key[i % len(key)]
        return bytes(result)

    @staticmethod
    def _bit_shift(data: bytes, amount: int) -> bytes:
        amount = amount % 8
        result = bytearray(len(data))
        for i in range(len(data)):
            result[i] = ((data[i] << amount) | (data[i] >> (8 - amount))) & 0xFF
        return bytes(result)

    @staticmethod
    def _bit_unshift(data: bytes, amount: int) -> bytes:
        amount = amount % 8
        result = bytearray(len(data))
        for i in range(len(data)):
            result[i] = ((data[i] >> amount) | (data[i] << (8 - amount))) & 0xFF
        return bytes(result)

    @staticmethod
    def _interleave(data: bytes, factor: int) -> bytes:
        """Split data into `factor` streams and interleave them."""
        if factor <= 1:
            return data
        streams = [bytearray() for _ in range(factor)]
        for i, b in enumerate(data):
            streams[i % factor].append(b)
        return b''.join(bytes(s) for s in streams)

    @staticmethod
    def _deinterleave(data: bytes, factor: int) -> bytes:
        """Reverse interleaving."""
        if factor <= 1:
            return data
        stream_len = len(data) // factor
        remainder = len(data) % factor
        streams = []
        pos = 0
        for i in range(factor):
            slen = stream_len + (1 if i < remainder else 0)
            streams.append(data[pos:pos + slen])
            pos += slen
        # Reconstruct original order
        result = bytearray()
        max_len = max(len(s) for s in streams)
        for i in range(max_len):
            for s in streams:
                if i < len(s):
                    result.append(s[i])
        return bytes(result)

    @staticmethod
    def _channel_split(data: bytes, channels: int) -> bytes:
        """Rearrange bytes into channel planes (like RGB -> RRR...GGG...BBB...)."""
        if channels <= 1:
            return data
        planes = [bytearray() for _ in range(channels)]
        for i, b in enumerate(data):
            planes[i % channels].append(b)
        return b''.join(bytes(p) for p in planes)

    @staticmethod
    def _channel_merge(data: bytes, channels: int) -> bytes:
        """Reverse channel split (RRR...GGG...BBB... -> RGBRGB...)."""
        if channels <= 1:
            return data
        plane_size = len(data) // channels
        remainder = len(data) % channels
        planes = []
        pos = 0
        for i in range(channels):
            psize = plane_size + (1 if i < remainder else 0)
            planes.append(data[pos:pos + psize])
            pos += psize
        result = bytearray()
        max_len = max(len(p) for p in planes)
        for i in range(max_len):
            for p in planes:
                if i < len(p):
                    result.append(p[i])
        return bytes(result)


class CompressionEngine:
    """Handles compression/decompression for custom formats."""

    @staticmethod
    def compress(data: bytes, method: str) -> bytes:
        if method == "none":
            return data
        elif method == "zlib":
            return zlib.compress(data)
        elif method == "rle":
            return CompressionEngine._rle_encode(data)
        elif method == "lz4":
            try:
                import lz4.block
                return lz4.block.compress(data)
            except ImportError:
                print("  Warning: lz4 not available, falling back to zlib")
                return zlib.compress(data)
        return data

    @staticmethod
    def decompress(data: bytes, method: str) -> bytes:
        if method == "none":
            return data
        elif method == "zlib":
            try:
                return zlib.decompress(data)
            except zlib.error:
                return data  # Data wasn't actually zlib compressed
        elif method == "rle":
            return CompressionEngine._rle_decode(data)
        elif method == "lz4":
            try:
                import lz4.block
                return lz4.block.decompress(data)
            except ImportError:
                try:
                    return zlib.decompress(data)
                except:
                    return data
        return data

    @staticmethod
    def _rle_encode(data: bytes) -> bytes:
        """Simple run-length encoding."""
        if not data:
            return b''
        result = bytearray()
        i = 0
        while i < len(data):
            run_byte = data[i]
            run_len = 1
            while i + run_len < len(data) and data[i + run_len] == run_byte and run_len < 255:
                run_len += 1
            result.append(run_len)
            result.append(run_byte)
            i += run_len
        return bytes(result)

    @staticmethod
    def _rle_decode(data: bytes) -> bytes:
        """Decode RLE."""
        result = bytearray()
        i = 0
        while i + 1 < len(data):
            run_len = data[i]
            run_byte = data[i + 1]
            result.extend([run_byte] * run_len)
            i += 2
        return bytes(result)


class EncryptionEngine:
    """AES-256 encryption for custom formats."""

    @staticmethod
    def encrypt(data: bytes, password: str) -> bytes:
        """Encrypt data with AES-256. Returns salt + nonce + ciphertext."""
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        import os

        salt = os.urandom(16)
        key = EncryptionEngine._derive_key(password, salt)
        nonce = os.urandom(12)

        aesgcm = AESGCM(key)
        ciphertext = aesgcm.encrypt(nonce, data, None)

        return salt + nonce + ciphertext

    @staticmethod
    def decrypt(data: bytes, password: str) -> bytes:
        """Decrypt data. Expects salt (16) + nonce (12) + ciphertext."""
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM

        if len(data) < 28:
            raise ValueError("Data too short to contain encryption headers")

        salt = data[:16]
        nonce = data[16:28]
        ciphertext = data[28:]

        key = EncryptionEngine._derive_key(password, salt)
        aesgcm = AESGCM(key)

        try:
            return aesgcm.decrypt(nonce, ciphertext, None)
        except Exception:
            raise ValueError("Decryption failed — wrong password or corrupted data")

    @staticmethod
    def _derive_key(password: str, salt: bytes) -> bytes:
        """Derive a 256-bit key from password using PBKDF2 (Argon2 if available)."""
        try:
            # Try argon2
            import argon2
            hasher = argon2.PasswordHasher(
                time_cost=2, memory_cost=65536, parallelism=1, hash_len=32
            )
            # argon2-cffi doesn't expose raw key derivation easily,
            # fall through to PBKDF2
            raise ImportError()
        except ImportError:
            # PBKDF2 fallback
            from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
            from cryptography.hazmat.primitives import hashes

            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=100_000,
            )
            return kdf.derive(password.encode('utf-8'))


class ChecksumEngine:
    """File integrity checksums."""

    @staticmethod
    def compute(data: bytes, method: str) -> bytes:
        if method == "crc32":
            return struct.pack("<I", zlib.crc32(data) & 0xFFFFFFFF)
        elif method == "sha256":
            return hashlib.sha256(data).digest()
        return b''

    @staticmethod
    def verify(data: bytes, checksum: bytes, method: str) -> bool:
        expected = ChecksumEngine.compute(data, method)
        return expected == checksum

    @staticmethod
    def checksum_size(method: str) -> int:
        if method == "crc32":
            return 4
        elif method == "sha256":
            return 32
        return 0
