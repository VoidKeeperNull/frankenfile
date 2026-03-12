"""
Format Registry — knows how to identify, strip, and apply file format headers.
Built-in formats + user-defined custom formats.
"""

import json
import os
import struct

CUSTOM_FORMATS_DIR = os.path.expanduser("~/.frankenfile/formats")


class FormatRegistry:
    def __init__(self):
        self.builtin_formats = self._init_builtins()
        self.custom_formats = self._load_custom_formats()

    def get_format(self, ext: str) -> dict | None:
        ext = ext.upper()
        if ext in self.custom_formats:
            return self.custom_formats[ext]
        return self.builtin_formats.get(ext)

    def is_custom(self, ext: str) -> bool:
        return ext.upper() in self.custom_formats

    def register_custom(self, ext: str, fmt: dict):
        ext = ext.upper()
        self.custom_formats[ext] = fmt
        self._save_custom_format(ext, fmt)

    def remove_custom(self, ext: str):
        ext = ext.upper()
        self.custom_formats.pop(ext, None)
        path = os.path.join(CUSTOM_FORMATS_DIR, f"{ext}.json")
        if os.path.exists(path):
            os.remove(path)

    def _save_custom_format(self, ext: str, fmt: dict):
        os.makedirs(CUSTOM_FORMATS_DIR, exist_ok=True)
        path = os.path.join(CUSTOM_FORMATS_DIR, f"{ext}.json")
        with open(path, "w") as f:
            json.dump(fmt, f, indent=2)

    def _load_custom_formats(self) -> dict:
        formats = {}
        if not os.path.exists(CUSTOM_FORMATS_DIR):
            return formats
        for fname in os.listdir(CUSTOM_FORMATS_DIR):
            if fname.endswith(".json"):
                ext = fname[:-5].upper()
                with open(os.path.join(CUSTOM_FORMATS_DIR, fname)) as f:
                    formats[ext] = json.load(f)
        return formats

    def _init_builtins(self) -> dict:
        return {
            # ═══════════════════════════════
            # IMAGES
            # ═══════════════════════════════
            "BMP": {
                "category": "image",
                "compressed": False,
                "magic": bytes([0x42, 0x4D]),
                "strip": self._strip_bmp,
                "apply": self._apply_bmp,
                "description": "Windows Bitmap",
            },
            "PNG": {
                "category": "image",
                "compressed": True,
                "magic": bytes([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A]),
                "strip": self._strip_png,
                "apply": self._apply_png,
                "description": "Portable Network Graphics",
            },
            "JPG": {
                "category": "image",
                "compressed": True,
                "magic": bytes([0xFF, 0xD8, 0xFF]),
                "strip": self._strip_jpg,
                "apply": self._apply_jpg,
                "description": "JPEG Image",
            },
            "JPEG": {
                "category": "image",
                "compressed": True,
                "magic": bytes([0xFF, 0xD8, 0xFF]),
                "strip": self._strip_jpg,
                "apply": self._apply_jpg,
                "description": "JPEG Image",
            },
            "GIF": {
                "category": "image",
                "compressed": True,
                "magic": b"GIF89a",
                "strip": self._strip_gif,
                "apply": self._apply_gif,
                "description": "Graphics Interchange Format",
            },
            "WEBP": {
                "category": "image",
                "compressed": True,
                "magic": b"RIFF",
                "strip": self._strip_webp,
                "apply": self._apply_webp,
                "description": "WebP Image",
            },
            "TIFF": {
                "category": "image",
                "compressed": False,
                "magic": bytes([0x49, 0x49, 0x2A, 0x00]),
                "strip": self._strip_tiff,
                "apply": self._apply_tiff,
                "description": "Tagged Image File Format",
            },
            "TGA": {
                "category": "image",
                "compressed": False,
                "magic": b"",
                "strip": self._strip_tga,
                "apply": self._apply_tga,
                "description": "Targa Image",
            },
            "ICO": {
                "category": "image",
                "compressed": False,
                "magic": bytes([0x00, 0x00, 0x01, 0x00]),
                "strip": self._strip_ico,
                "apply": self._apply_ico,
                "description": "Windows Icon",
            },

            # ═══════════════════════════════
            # AUDIO
            # ═══════════════════════════════
            "WAV": {
                "category": "audio",
                "compressed": False,
                "magic": b"RIFF",
                "strip": self._strip_wav,
                "apply": self._apply_wav,
                "description": "Waveform Audio",
            },
            "MP3": {
                "category": "audio",
                "compressed": True,
                "magic": bytes([0xFF, 0xFB]),
                "strip": self._strip_mp3,
                "apply": self._apply_mp3,
                "description": "MPEG Layer 3 Audio",
            },
            "FLAC": {
                "category": "audio",
                "compressed": True,
                "magic": b"fLaC",
                "strip": self._strip_flac,
                "apply": self._apply_flac,
                "description": "Free Lossless Audio Codec",
            },
            "OGG": {
                "category": "audio",
                "compressed": True,
                "magic": b"OggS",
                "strip": self._strip_ogg,
                "apply": self._apply_ogg,
                "description": "Ogg Vorbis Audio",
            },
            "AIFF": {
                "category": "audio",
                "compressed": False,
                "magic": b"FORM",
                "strip": self._strip_aiff,
                "apply": self._apply_aiff,
                "description": "Audio Interchange File Format",
            },

            # ═══════════════════════════════
            # VIDEO
            # ═══════════════════════════════
            "MP4": {
                "category": "video",
                "compressed": True,
                "magic": b"",  # MP4 uses ftyp box, variable offset
                "strip": self._strip_mp4,
                "apply": self._apply_mp4,
                "description": "MPEG-4 Video",
            },
            "AVI": {
                "category": "video",
                "compressed": True,
                "magic": b"RIFF",
                "strip": self._strip_avi,
                "apply": self._apply_avi,
                "description": "Audio Video Interleave",
            },
            "WEBM": {
                "category": "video",
                "compressed": True,
                "magic": bytes([0x1A, 0x45, 0xDF, 0xA3]),
                "strip": self._strip_webm,
                "apply": self._apply_webm,
                "description": "WebM Video",
            },
            "MKV": {
                "category": "video",
                "compressed": True,
                "magic": bytes([0x1A, 0x45, 0xDF, 0xA3]),
                "strip": self._strip_webm,  # same container as webm (matroska)
                "apply": self._apply_mkv,
                "description": "Matroska Video",
            },

            # ═══════════════════════════════
            # DOCUMENTS
            # ═══════════════════════════════
            "PDF": {
                "category": "document",
                "compressed": True,
                "magic": b"%PDF",
                "strip": self._strip_pdf,
                "apply": self._apply_pdf,
                "description": "Portable Document Format",
            },
            "RTF": {
                "category": "document",
                "compressed": False,
                "magic": b"{\\rtf",
                "strip": self._strip_rtf,
                "apply": self._apply_rtf,
                "description": "Rich Text Format",
            },
            "DOCX": {
                "category": "document",
                "compressed": True,
                "magic": bytes([0x50, 0x4B, 0x03, 0x04]),  # ZIP-based
                "strip": self._strip_zip_based,
                "apply": self._apply_docx,
                "description": "Microsoft Word Document",
            },
            "DOC": {
                "category": "document",
                "compressed": True,
                "magic": bytes([0xD0, 0xCF, 0x11, 0xE0, 0xA1, 0xB1, 0x1A, 0xE1]),
                "strip": self._strip_ole,
                "apply": self._apply_doc,
                "description": "Microsoft Word Document (Legacy)",
            },
            "ODT": {
                "category": "document",
                "compressed": True,
                "magic": bytes([0x50, 0x4B, 0x03, 0x04]),
                "strip": self._strip_zip_based,
                "apply": self._apply_odt,
                "description": "OpenDocument Text",
            },

            # ═══════════════════════════════
            # ARCHIVES
            # ═══════════════════════════════
            "ZIP": {
                "category": "archive",
                "compressed": True,
                "magic": bytes([0x50, 0x4B, 0x03, 0x04]),
                "strip": self._strip_zip,
                "apply": self._apply_zip,
                "description": "ZIP Archive",
            },
            "TAR": {
                "category": "archive",
                "compressed": False,
                "magic": b"",  # tar has magic at offset 257
                "strip": self._strip_tar,
                "apply": self._apply_tar,
                "description": "Tape Archive",
            },
            "GZ": {
                "category": "archive",
                "compressed": True,
                "magic": bytes([0x1F, 0x8B]),
                "strip": self._strip_gz,
                "apply": self._apply_gz,
                "description": "Gzip Compressed",
            },
            "7Z": {
                "category": "archive",
                "compressed": True,
                "magic": bytes([0x37, 0x7A, 0xBC, 0xAF, 0x27, 0x1C]),
                "strip": self._strip_7z,
                "apply": self._apply_7z,
                "description": "7-Zip Archive",
            },

            # ═══════════════════════════════
            # RAW / TEXT
            # ═══════════════════════════════
            "TXT": {
                "category": "text",
                "compressed": False,
                "magic": b"",
                "strip": self._strip_none,
                "apply": self._apply_none,
                "description": "Plain Text",
            },
            "CSV": {
                "category": "text",
                "compressed": False,
                "magic": b"",
                "strip": self._strip_none,
                "apply": self._apply_none,
                "description": "Comma-Separated Values",
            },
            "JSON": {
                "category": "text",
                "compressed": False,
                "magic": b"",
                "strip": self._strip_none,
                "apply": self._apply_none,
                "description": "JSON Data",
            },
            "XML": {
                "category": "text",
                "compressed": False,
                "magic": b"<?xml",
                "strip": self._strip_xml_header,
                "apply": self._apply_xml_header,
                "description": "XML Document",
            },
            "HTML": {
                "category": "text",
                "compressed": False,
                "magic": b"",
                "strip": self._strip_none,
                "apply": self._apply_html,
                "description": "HTML Document",
            },
            "BIN": {
                "category": "raw",
                "compressed": False,
                "magic": b"",
                "strip": self._strip_none,
                "apply": self._apply_none,
                "description": "Raw Binary",
            },
            "RAW": {
                "category": "raw",
                "compressed": False,
                "magic": b"",
                "strip": self._strip_none,
                "apply": self._apply_none,
                "description": "Raw Data",
            },

            # ═══════════════════════════════
            # SPREADSHEETS
            # ═══════════════════════════════
            "XLSX": {
                "category": "spreadsheet",
                "compressed": True,
                "magic": bytes([0x50, 0x4B, 0x03, 0x04]),
                "strip": self._strip_zip_based,
                "apply": self._apply_xlsx,
                "description": "Microsoft Excel Spreadsheet",
            },
            "XLS": {
                "category": "spreadsheet",
                "compressed": True,
                "magic": bytes([0xD0, 0xCF, 0x11, 0xE0, 0xA1, 0xB1, 0x1A, 0xE1]),
                "strip": self._strip_ole,
                "apply": self._apply_xls,
                "description": "Microsoft Excel Spreadsheet (Legacy)",
            },

            # ═══════════════════════════════
            # EXECUTABLES / CODE
            # ═══════════════════════════════
            "EXE": {
                "category": "executable",
                "compressed": False,
                "magic": bytes([0x4D, 0x5A]),
                "strip": self._strip_exe,
                "apply": self._apply_exe,
                "description": "Windows Executable",
            },
            "ELF": {
                "category": "executable",
                "compressed": False,
                "magic": bytes([0x7F, 0x45, 0x4C, 0x46]),
                "strip": self._strip_elf,
                "apply": self._apply_elf,
                "description": "Linux Executable (ELF)",
            },
        }

    # ═══════════════════════════════════════════════════════════════
    # STRIP functions — remove format headers, return raw payload
    # ═══════════════════════════════════════════════════════════════

    def _strip_none(self, data: bytes) -> tuple[bytes, dict]:
        """No header to strip."""
        return data, {"header_size": 0}

    def _strip_bmp(self, data: bytes) -> tuple[bytes, dict]:
        if len(data) < 54:
            return data, {"header_size": 0}
        offset = struct.unpack_from("<I", data, 10)[0]
        header = data[:offset]
        return data[offset:], {
            "header_size": offset,
            "header_bytes": header.hex(),
            "width": struct.unpack_from("<i", data, 18)[0],
            "height": struct.unpack_from("<i", data, 22)[0],
            "bpp": struct.unpack_from("<H", data, 28)[0],
        }

    def _strip_png(self, data: bytes) -> tuple[bytes, dict]:
        # PNG: 8-byte signature + chunks (IHDR, IDAT, IEND, etc.)
        # We strip the signature and return everything after
        if data[:8] == b'\x89PNG\r\n\x1a\n':
            return data[8:], {"header_size": 8, "header_bytes": data[:8].hex(), "compressed": True, "chunk_based": True}
        return data, {"header_size": 0}

    def _strip_jpg(self, data: bytes) -> tuple[bytes, dict]:
        # JPEG: starts with FF D8 FF, ends with FF D9
        if data[:2] == b'\xff\xd8':
            # Find end of headers (scan for SOS marker FF DA)
            pos = 2
            while pos < len(data) - 1:
                if data[pos] == 0xFF and data[pos + 1] == 0xDA:
                    return data[pos:], {"header_size": pos, "header_bytes": data[:pos].hex(), "compressed": True}
                if data[pos] == 0xFF and data[pos + 1] != 0x00:
                    if pos + 3 < len(data):
                        seg_len = struct.unpack(">H", data[pos + 2:pos + 4])[0]
                        pos += 2 + seg_len
                    else:
                        break
                else:
                    pos += 1
        return data[2:], {"header_size": 2, "header_bytes": data[:2].hex(), "compressed": True}

    def _strip_gif(self, data: bytes) -> tuple[bytes, dict]:
        # GIF: 6-byte header + logical screen descriptor (7 bytes) + ...
        if data[:3] == b'GIF':
            return data[13:], {"header_size": 13, "header_bytes": data[:13].hex(), "compressed": True}
        return data, {"header_size": 0}

    def _strip_webp(self, data: bytes) -> tuple[bytes, dict]:
        # RIFF....WEBP
        if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
            return data[12:], {"header_size": 12, "header_bytes": data[:12].hex(), "compressed": True}
        return data, {"header_size": 0}

    def _strip_tiff(self, data: bytes) -> tuple[bytes, dict]:
        if data[:2] in (b'II', b'MM'):
            return data[8:], {"header_size": 8, "header_bytes": data[:8].hex(), "byte_order": data[:2].decode()}
        return data, {"header_size": 0}

    def _strip_tga(self, data: bytes) -> tuple[bytes, dict]:
        if len(data) >= 18:
            return data[18:], {"header_size": 18, "header_bytes": data[:18].hex()}
        return data, {"header_size": 0}

    def _strip_ico(self, data: bytes) -> tuple[bytes, dict]:
        if data[:4] == b'\x00\x00\x01\x00':
            num_images = struct.unpack_from("<H", data, 4)[0]
            header_end = 6 + (num_images * 16)
            return data[header_end:], {"header_size": header_end, "header_bytes": data[:header_end].hex()}
        return data, {"header_size": 0}

    def _strip_wav(self, data: bytes) -> tuple[bytes, dict]:
        if data[:4] == b'RIFF' and data[8:12] == b'WAVE':
            # Find 'data' chunk
            pos = 12
            while pos < len(data) - 8:
                chunk_id = data[pos:pos + 4]
                chunk_size = struct.unpack_from("<I", data, pos + 4)[0]
                if chunk_id == b'data':
                    header_end = pos + 8
                    return data[header_end:header_end + chunk_size], {
                        "header_size": header_end,
                        "header_bytes": data[:header_end].hex(),
                        "sample_rate": struct.unpack_from("<I", data, 24)[0],
                        "channels": struct.unpack_from("<H", data, 22)[0],
                        "bps": struct.unpack_from("<H", data, 34)[0],
                        "data_size": chunk_size,
                    }
                pos += 8 + chunk_size
                if chunk_size % 2:
                    pos += 1
        return data[44:], {"header_size": 44}

    def _strip_mp3(self, data: bytes) -> tuple[bytes, dict]:
        # Skip ID3v2 tag if present
        pos = 0
        if data[:3] == b'ID3':
            size_bytes = data[6:10]
            tag_size = ((size_bytes[0] & 0x7F) << 21 |
                        (size_bytes[1] & 0x7F) << 14 |
                        (size_bytes[2] & 0x7F) << 7 |
                        (size_bytes[3] & 0x7F))
            pos = 10 + tag_size
        return data[pos:], {"header_size": pos, "header_bytes": data[:pos].hex() if pos > 0 else "", "compressed": True, "had_id3": pos > 0}

    def _strip_flac(self, data: bytes) -> tuple[bytes, dict]:
        if data[:4] == b'fLaC':
            return data[4:], {"header_size": 4, "header_bytes": data[:4].hex(), "compressed": True}
        return data, {"header_size": 0}

    def _strip_ogg(self, data: bytes) -> tuple[bytes, dict]:
        if data[:4] == b'OggS':
            return data[4:], {"header_size": 4, "header_bytes": data[:4].hex(), "compressed": True}
        return data, {"header_size": 0}

    def _strip_aiff(self, data: bytes) -> tuple[bytes, dict]:
        if data[:4] == b'FORM' and data[8:12] == b'AIFF':
            return data[12:], {"header_size": 12, "header_bytes": data[:12].hex()}
        return data, {"header_size": 0}

    def _strip_mp4(self, data: bytes) -> tuple[bytes, dict]:
        # MP4 uses boxes/atoms. Look for 'ftyp' box
        if len(data) >= 8 and data[4:8] == b'ftyp':
            box_size = struct.unpack(">I", data[:4])[0]
            return data[box_size:], {"header_size": box_size, "header_bytes": data[:box_size].hex(), "compressed": True}
        return data, {"header_size": 0}

    def _strip_avi(self, data: bytes) -> tuple[bytes, dict]:
        if data[:4] == b'RIFF' and data[8:12] == b'AVI ':
            return data[12:], {"header_size": 12, "header_bytes": data[:12].hex(), "compressed": True}
        return data, {"header_size": 0}

    def _strip_webm(self, data: bytes) -> tuple[bytes, dict]:
        # EBML header
        if data[:4] == b'\x1a\x45\xdf\xa3':
            return data[4:], {"header_size": 4, "header_bytes": data[:4].hex(), "compressed": True}
        return data, {"header_size": 0}

    def _strip_pdf(self, data: bytes) -> tuple[bytes, dict]:
        if data[:5] == b'%PDF-':
            # Find end of first line
            nl = data.index(b'\n') if b'\n' in data else 8
            return data[nl + 1:], {"header_size": nl + 1, "header_bytes": data[:nl + 1].hex(), "version": data[:nl].decode(errors='replace')}
        return data, {"header_size": 0}

    def _strip_rtf(self, data: bytes) -> tuple[bytes, dict]:
        if data[:5] == b'{\\rtf':
            return data[5:], {"header_size": 5}
        return data, {"header_size": 0}

    def _strip_zip_based(self, data: bytes) -> tuple[bytes, dict]:
        """For ZIP-based formats (DOCX, XLSX, ODT, etc.)"""
        if data[:4] == b'PK\x03\x04':
            return data[4:], {"header_size": 4, "compressed": True, "zip_based": True}
        return data, {"header_size": 0}

    def _strip_zip(self, data: bytes) -> tuple[bytes, dict]:
        if data[:4] == b'PK\x03\x04':
            return data[4:], {"header_size": 4, "compressed": True}
        return data, {"header_size": 0}

    def _strip_ole(self, data: bytes) -> tuple[bytes, dict]:
        """OLE2 compound document (DOC, XLS, PPT)"""
        magic = bytes([0xD0, 0xCF, 0x11, 0xE0, 0xA1, 0xB1, 0x1A, 0xE1])
        if data[:8] == magic:
            return data[8:], {"header_size": 8, "compressed": True}
        return data, {"header_size": 0}

    def _strip_tar(self, data: bytes) -> tuple[bytes, dict]:
        # Tar magic at offset 257
        if len(data) > 262 and data[257:262] == b'ustar':
            return data[512:], {"header_size": 512}
        return data, {"header_size": 0}

    def _strip_gz(self, data: bytes) -> tuple[bytes, dict]:
        if data[:2] == b'\x1f\x8b':
            return data[10:], {"header_size": 10, "compressed": True}
        return data, {"header_size": 0}

    def _strip_7z(self, data: bytes) -> tuple[bytes, dict]:
        magic = bytes([0x37, 0x7A, 0xBC, 0xAF, 0x27, 0x1C])
        if data[:6] == magic:
            return data[32:], {"header_size": 32, "compressed": True}
        return data, {"header_size": 0}

    def _strip_xml_header(self, data: bytes) -> tuple[bytes, dict]:
        if data[:5] == b'<?xml':
            end = data.find(b'?>')
            if end > 0:
                return data[end + 2:], {"header_size": end + 2}
        return data, {"header_size": 0}

    def _strip_exe(self, data: bytes) -> tuple[bytes, dict]:
        if data[:2] == b'MZ':
            # PE header offset at 0x3C
            if len(data) >= 64:
                pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
                return data[pe_offset:], {"header_size": pe_offset}
            return data[2:], {"header_size": 2}
        return data, {"header_size": 0}

    def _strip_elf(self, data: bytes) -> tuple[bytes, dict]:
        if data[:4] == b'\x7fELF':
            # ELF header is 52 bytes (32-bit) or 64 bytes (64-bit)
            if len(data) > 4 and data[4] == 2:
                return data[64:], {"header_size": 64}
            return data[52:], {"header_size": 52}
        return data, {"header_size": 0}

    # ═══════════════════════════════════════════════════════════════
    # APPLY functions — wrap raw payload in format headers
    # ═══════════════════════════════════════════════════════════════

    def _apply_none(self, data: bytes, **kwargs) -> bytes:
        return data

    def _apply_bmp(self, data: bytes, **kwargs) -> bytes:
        # Calculate dimensions — make it roughly square
        bpp = 24
        bytes_per_pixel = bpp // 8
        num_pixels = len(data) // bytes_per_pixel
        if num_pixels == 0:
            num_pixels = 1
        width = int(num_pixels ** 0.5)
        if width == 0:
            width = 1
        height = (num_pixels // width) + (1 if num_pixels % width else 0)
        row_size = ((width * bytes_per_pixel + 3) // 4) * 4
        pixel_data_size = row_size * height

        # Pad data to fit
        padded = data[:pixel_data_size].ljust(pixel_data_size, b'\x00')

        file_size = 54 + pixel_data_size
        header = struct.pack("<2sIHHI",
                             b'BM', file_size, 0, 0, 54)
        info = struct.pack("<IiiHHIIiiII",
                           40, width, height, 1, bpp, 0,
                           pixel_data_size, 2835, 2835, 0, 0)
        return header + info + padded

    def _apply_png(self, data: bytes, **kwargs) -> bytes:
        import zlib
        # Minimal valid PNG wrapping raw data as pixels
        bpp = 3
        num_pixels = len(data) // bpp
        width = max(1, int(num_pixels ** 0.5))
        height = max(1, (num_pixels // width) + (1 if num_pixels % width else 0))
        row_bytes = width * bpp
        needed = height * row_bytes
        padded = data[:needed].ljust(needed, b'\x00')

        # Add filter byte (0 = None) to each row
        raw_rows = b''
        for y in range(height):
            raw_rows += b'\x00' + padded[y * row_bytes:(y + 1) * row_bytes]

        compressed = zlib.compress(raw_rows)

        # Build PNG
        sig = b'\x89PNG\r\n\x1a\n'

        def make_chunk(chunk_type, chunk_data):
            c = chunk_type + chunk_data
            crc = struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)
            return struct.pack(">I", len(chunk_data)) + c + crc

        ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
        ihdr = make_chunk(b'IHDR', ihdr_data)
        idat = make_chunk(b'IDAT', compressed)
        iend = make_chunk(b'IEND', b'')

        return sig + ihdr + idat + iend

    def _apply_jpg(self, data: bytes, **kwargs) -> bytes:
        # Minimal JPEG wrapper — SOI + APP0 + raw data + EOI
        soi = b'\xFF\xD8'
        # JFIF APP0 marker
        app0 = b'\xFF\xE0'
        app0_data = b'\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00'
        # SOS marker (start of scan) — signals raw data follows
        sos = b'\xFF\xDA'
        sos_header = b'\x00\x08\x01\x01\x00\x00\x3F\x00'
        eoi = b'\xFF\xD9'
        return soi + app0 + app0_data + sos + sos_header + data + eoi

    def _apply_gif(self, data: bytes, **kwargs) -> bytes:
        width = max(1, int((len(data) / 3) ** 0.5))
        height = max(1, len(data) // (width * 3) + 1)
        header = b'GIF89a'
        lsd = struct.pack("<HH", width, height) + b'\x00\x00\x00'
        trailer = b'\x3B'
        return header + lsd + data + trailer

    def _apply_webp(self, data: bytes, **kwargs) -> bytes:
        file_size = 4 + len(data)
        header = b'RIFF' + struct.pack("<I", file_size) + b'WEBP'
        return header + data

    def _apply_tiff(self, data: bytes, **kwargs) -> bytes:
        header = b'II' + struct.pack("<HI", 42, 8)
        return header + data

    def _apply_tga(self, data: bytes, **kwargs) -> bytes:
        width = max(1, int((len(data) / 3) ** 0.5))
        height = max(1, len(data) // (width * 3) + 1)
        header = struct.pack("<BBBHHBHHHHBB",
                             0, 0, 2, 0, 0, 0, 0, 0, width, height, 24, 0)
        return header + data

    def _apply_ico(self, data: bytes, **kwargs) -> bytes:
        header = b'\x00\x00\x01\x00\x01\x00'  # 1 image
        entry = struct.pack("<BBBBHHIH",
                            32, 32, 0, 0, 1, 32, len(data), 22)
        return header + entry + data

    def _apply_wav(self, data: bytes, **kwargs) -> bytes:
        sample_rate = 44100
        channels = 1
        bps = 16
        byte_rate = sample_rate * channels * (bps // 8)
        block_align = channels * (bps // 8)
        data_size = len(data)
        file_size = 36 + data_size

        header = struct.pack("<4sI4s4sIHHIIHH4sI",
                             b'RIFF', file_size, b'WAVE',
                             b'fmt ', 16, 1, channels,
                             sample_rate, byte_rate, block_align, bps,
                             b'data', data_size)
        return header + data

    def _apply_mp3(self, data: bytes, **kwargs) -> bytes:
        # Minimal MP3 — just an ID3v2 tag + raw data
        id3_header = b'ID3\x03\x00\x00\x00\x00\x00\x00'
        return id3_header + data

    def _apply_flac(self, data: bytes, **kwargs) -> bytes:
        return b'fLaC' + data

    def _apply_ogg(self, data: bytes, **kwargs) -> bytes:
        return b'OggS' + data

    def _apply_aiff(self, data: bytes, **kwargs) -> bytes:
        file_size = 4 + len(data)
        header = b'FORM' + struct.pack(">I", file_size) + b'AIFF'
        return header + data

    def _apply_mp4(self, data: bytes, **kwargs) -> bytes:
        ftyp = b'isom\x00\x00\x00\x00isomavc1'
        box_size = 8 + len(ftyp)
        header = struct.pack(">I", box_size) + b'ftyp' + ftyp
        return header + data

    def _apply_avi(self, data: bytes, **kwargs) -> bytes:
        file_size = 4 + len(data)
        header = b'RIFF' + struct.pack("<I", file_size) + b'AVI '
        return header + data

    def _apply_webm(self, data: bytes, **kwargs) -> bytes:
        return b'\x1a\x45\xdf\xa3' + data

    def _apply_mkv(self, data: bytes, **kwargs) -> bytes:
        return b'\x1a\x45\xdf\xa3' + data

    def _apply_pdf(self, data: bytes, **kwargs) -> bytes:
        header = b'%PDF-1.4\n'
        footer = b'\n%%EOF'
        return header + data + footer

    def _apply_rtf(self, data: bytes, **kwargs) -> bytes:
        return b'{\\rtf1\\ansi ' + data + b'}'

    def _apply_docx(self, data: bytes, **kwargs) -> bytes:
        return b'PK\x03\x04' + data

    def _apply_doc(self, data: bytes, **kwargs) -> bytes:
        magic = bytes([0xD0, 0xCF, 0x11, 0xE0, 0xA1, 0xB1, 0x1A, 0xE1])
        return magic + data

    def _apply_odt(self, data: bytes, **kwargs) -> bytes:
        return b'PK\x03\x04' + data

    def _apply_zip(self, data: bytes, **kwargs) -> bytes:
        return b'PK\x03\x04' + data

    def _apply_xlsx(self, data: bytes, **kwargs) -> bytes:
        return b'PK\x03\x04' + data

    def _apply_xls(self, data: bytes, **kwargs) -> bytes:
        magic = bytes([0xD0, 0xCF, 0x11, 0xE0, 0xA1, 0xB1, 0x1A, 0xE1])
        return magic + data

    def _apply_tar(self, data: bytes, **kwargs) -> bytes:
        # Minimal tar header (512 bytes)
        header = bytearray(512)
        name = b'frankenfile.dat'
        header[:len(name)] = name
        header[100:108] = b'0000644\x00'  # mode
        header[108:116] = b'0001000\x00'  # uid
        header[116:124] = b'0001000\x00'  # gid
        size_oct = format(len(data), '011o').encode()
        header[124:136] = size_oct + b'\x00'
        header[257:262] = b'ustar'
        header[263:265] = b'00'
        # Checksum
        header[148:156] = b'        '
        cksum = sum(header) & 0o777777
        header[148:155] = format(cksum, '06o').encode() + b'\x00'
        # Pad data to 512-byte boundary
        padding = (512 - (len(data) % 512)) % 512
        return bytes(header) + data + b'\x00' * padding + b'\x00' * 1024

    def _apply_gz(self, data: bytes, **kwargs) -> bytes:
        header = b'\x1f\x8b\x08\x00\x00\x00\x00\x00\x00\x03'
        return header + data

    def _apply_7z(self, data: bytes, **kwargs) -> bytes:
        magic = bytes([0x37, 0x7A, 0xBC, 0xAF, 0x27, 0x1C])
        version = bytes([0x00, 0x04])
        padding = b'\x00' * 24
        return magic + version + padding + data

    def _apply_html(self, data: bytes, **kwargs) -> bytes:
        header = b'<!DOCTYPE html><html><body><pre>'
        footer = b'</pre></body></html>'
        return header + data + footer

    def _apply_xml_header(self, data: bytes, **kwargs) -> bytes:
        return b'<?xml version="1.0" encoding="UTF-8"?>' + data

    def _apply_exe(self, data: bytes, **kwargs) -> bytes:
        # Minimal MZ header
        header = bytearray(64)
        header[0:2] = b'MZ'
        struct.pack_into("<I", header, 0x3C, 64)
        return bytes(header) + data

    def _apply_elf(self, data: bytes, **kwargs) -> bytes:
        header = bytearray(64)
        header[0:4] = b'\x7fELF'
        header[4] = 2   # 64-bit
        header[5] = 1   # little endian
        header[6] = 1   # ELF version
        return bytes(header) + data