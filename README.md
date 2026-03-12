# Frankenfile

> **Developed with AI assistance (Claude by Anthropic).** Architecture, design decisions, and implementation direction were driven by the developer throughout — Claude was used as a pair-programming and documentation tool. This project was made a bit of time ago. This project, along with most others on my page, were sitting on my drive and I figured I should post them here.

A command-line utility that performs byte-level file format conversion by swapping file headers rather than transcoding content. Frankenfile strips the header from a source file and replaces it with the header of the target format, producing a technically valid output file whose content is the raw data of the original.

Converting a WAV to a BMP doesn't interpret your audio as an image — it physically replaces the WAV header with a BMP header. The result is a valid BMP file that image viewers will open, but its pixel values are your original audio samples. The chaos is intentional.

## Install

```bash
pip install -e .
```

For full features (YAML configs, LZ4 compression):
```bash
pip install -e ".[full]"
```

## Usage

```bash
# Convert between any supported formats
frankenfile convert song.wav output.bmp
frankenfile convert photo.png output.mp3
frankenfile convert document.pdf output.exe

# List all supported formats (39 built-in)
frankenfile formats

# Inspect any file
frankenfile inspect mystery_file.xyz
```

## Supported Formats (39 Built-In)

| Category | Formats |
|---|---|
| Images | BMP, PNG, JPG/JPEG, GIF, WEBP, TIFF, TGA, ICO |
| Audio | WAV, MP3, FLAC, OGG, AIFF |
| Video | MP4, AVI, WEBM, MKV |
| Documents | PDF, RTF, DOCX, DOC, ODT |
| Spreadsheets | XLSX, XLS |
| Archives | ZIP, TAR, GZ, 7Z |
| Text | TXT, CSV, JSON, XML, HTML |
| Raw | BIN, RAW |
| Executables | EXE, ELF |

Files with unrecognised extensions are treated as raw binary — conversion proceeds regardless.

## Recovery System

Frankenfile can embed a recovery stack into converted files, allowing multi-step conversion chains to be traced and reversed.

```bash
# Embed recovery metadata during conversion
frankenfile convert song.wav step1.bmp --embed-recovery
frankenfile convert step1.bmp step2.png --embed-recovery
frankenfile convert step2.png step3.mp3 --embed-recovery

# Inspect the recovery stack
frankenfile inspect step3.mp3

# Recover to a specific format (must follow stack order)
frankenfile convert step3.mp3 recovered.png --recover-to PNG
```

Recovery through compressed formats (PNG, FLAC, ZIP, etc.) is destructive — compression mangles the embedded bytes. Uncompressed pairs (WAV ↔ BMP, AIFF ↔ TGA) preserve the stack intact.

```bash
# Save raw payload as a sidecar file
frankenfile convert input.mp4 output.png --preserve-raw
```

## Custom Formats

Define your own file formats with full control over structure, encoding, and security.

### Quick Define
```bash
frankenfile define MYFORMAT --header "DE AD BE EF" --footer "FE ED" --compression zlib
```

### YAML Definition
```yaml
# myformat.yaml
name: VKN
version: 3
magic_bytes: "56 4B 4E 00"
metadata_fields: [author, created, description]
chunks:
  enabled: true
  block_size: 512
  label_size: 4
  checksum: crc32
compression: zlib
transforms:
  - type: xor
    key: "deadbeef"
  - type: bit_shift
    amount: 3
  - type: interleave
    factor: 2
encryption:
  method: aes-256
  key_derivation: argon2
footer_hex: "00 4E 4B 56"
checksum: sha256
```

```bash
frankenfile define VKN --from-yaml myformat.yaml
frankenfile convert secret.txt secret.vkn --password "hunter2"
frankenfile convert secret.vkn recovered.txt --password "hunter2"
```

### Interactive Builder
```bash
frankenfile define MYFORMAT --interactive
```

### Custom Format Features

- **Magic bytes** — custom file signature
- **Metadata fields** — embedded key-value pairs (author, date, custom fields)
- **Chunk structure** — data split into labelled blocks with optional CRC32 checksums
- **Compression** — zlib, LZ4, or RLE
- **Byte transforms** — XOR, bit shift, interleave, reverse, channel split (applied in order, fully reversible)
- **AES-256 encryption** — password-protected with Argon2 key derivation
- **File checksums** — CRC32 or SHA256 integrity verification
- **Versioning** — evolve your format over time
- **Spec generator** — auto-generate technical documentation

```bash
frankenfile spec VKN
frankenfile spec VKN --output vkn_specification.md
```

### Manage Custom Formats
```bash
frankenfile undefine MYFORMAT
```

## Conversion Behaviour

| Pair | Behaviour |
|---|---|
| Uncompressed ↔ Uncompressed (WAV, BMP, AIFF, TGA) | Near-lossless. Raw bytes survive intact. |
| Any compressed format (PNG, MP3, FLAC, ZIP) | One-way. Compression reshapes data irreversibly. |
| Custom encrypted formats | Fully reversible with the correct password. |
