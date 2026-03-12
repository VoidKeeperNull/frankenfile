#!/usr/bin/env python3
"""
FRANKENFILE - The Unhinged File Format Converter
Brutally rips headers from files and stitches on new ones.
No hand-holding. No intermediate steps. Pure byte surgery.
"""

import argparse
import sys
import os

from core.converter import Converter
from core.registry import FormatRegistry
from core.custom_format import CustomFormatManager


def main():
    parser = argparse.ArgumentParser(
        prog="frankenfile",
        description="⚡ FRANKENFILE - Brute-force file format converter. "
                    "Rips headers off files and stitches on new ones.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  frankenfile convert song.wav output.bmp
  frankenfile convert image.png output.mp3
  frankenfile convert doc.pdf output.zip --embed-recovery
  frankenfile convert data.txt output.VKN --embed-recovery
  frankenfile define VKN --from-yaml my_format.yaml
  frankenfile define VKN --interactive
  frankenfile formats
  frankenfile inspect file.VKN
  frankenfile spec VKN --output vkn_spec.md
        """
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # --- convert ---
    convert_parser = subparsers.add_parser("convert", help="Convert a file")
    convert_parser.add_argument("input", help="Input file path")
    convert_parser.add_argument("output", help="Output file path (extension determines target format)")
    convert_parser.add_argument("--embed-recovery", action="store_true",
                                help="Embed recovery metadata for reversible conversion")
    convert_parser.add_argument("--recover-to", type=str, default=None,
                                help="Dig into recovery stack to recover to a specific format")
    convert_parser.add_argument("--preserve-raw", action="store_true",
                                help="Dump stripped raw payload to a .raw sidecar file")
    convert_parser.add_argument("--password", type=str, default=None,
                                help="Password for encrypted custom formats")

    # --- define ---
    define_parser = subparsers.add_parser("define", help="Define a custom file format")
    define_parser.add_argument("extension", help="File extension (without dot)")
    define_parser.add_argument("--from-yaml", type=str, help="Load format definition from YAML file")
    define_parser.add_argument("--interactive", action="store_true", help="Interactive format builder")
    define_parser.add_argument("--header", type=str, help="Magic bytes as hex string (e.g. '56 4B 4E 00')")
    define_parser.add_argument("--header-size", type=int, help="Total header size in bytes")
    define_parser.add_argument("--footer", type=str, help="Footer bytes as hex string")
    define_parser.add_argument("--compression", type=str, choices=["none", "zlib", "lz4", "rle"],
                                default="none", help="Compression method")

    # --- formats ---
    formats_parser = subparsers.add_parser("formats", help="List all known formats")
    formats_parser.add_argument("--custom-only", action="store_true", help="Only show custom formats")
    formats_parser.add_argument("--builtin-only", action="store_true", help="Only show built-in formats")

    # --- inspect ---
    inspect_parser = subparsers.add_parser("inspect", help="Inspect a file's format and recovery stack")
    inspect_parser.add_argument("file", help="File to inspect")

    # --- spec ---
    spec_parser = subparsers.add_parser("spec", help="Generate a format specification document")
    spec_parser.add_argument("extension", help="Format extension to document")
    spec_parser.add_argument("--output", type=str, help="Output file path (default: stdout)")

    # --- undefine ---
    undef_parser = subparsers.add_parser("undefine", help="Remove a custom format definition")
    undef_parser.add_argument("extension", help="Format extension to remove")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    registry = FormatRegistry()
    custom_mgr = CustomFormatManager(registry)
    converter = Converter(registry)

    if args.command == "convert":
        cmd_convert(args, converter, registry)
    elif args.command == "define":
        cmd_define(args, custom_mgr)
    elif args.command == "formats":
        cmd_formats(args, registry)
    elif args.command == "inspect":
        cmd_inspect(args, converter, registry)
    elif args.command == "spec":
        cmd_spec(args, registry, custom_mgr)
    elif args.command == "undefine":
        cmd_undefine(args, custom_mgr)


def cmd_convert(args, converter, registry):
    if not os.path.exists(args.input):
        print(f"Error: Input file '{args.input}' not found.")
        sys.exit(1)

    in_ext = os.path.splitext(args.input)[1].lstrip(".").upper()
    out_ext = os.path.splitext(args.output)[1].lstrip(".").upper()

    if not in_ext:
        in_ext = "RAW"
    if not out_ext:
        print("Error: Output file must have an extension.")
        sys.exit(1)

    print(f"⚡ FRANKENFILE")
    print(f"  Input:  {args.input} (.{in_ext})")
    print(f"  Output: {args.output} (.{out_ext})")

    in_fmt = registry.get_format(in_ext)
    out_fmt = registry.get_format(out_ext)

    if not in_fmt:
        print(f"  [{in_ext}] Unknown format — treating as raw")
    if not out_fmt:
        print(f"  [{out_ext}] Unknown format — treating as raw")

    result = converter.convert(
        input_path=args.input,
        output_path=args.output,
        in_ext=in_ext,
        out_ext=out_ext,
        embed_recovery_flag=args.embed_recovery,
        recover_to=args.recover_to,
        password=args.password,
    )

    if args.preserve_raw:
        raw_path = args.output + ".raw"
        with open(raw_path, "wb") as f:
            f.write(result["raw_payload"])
        print(f"  Raw payload saved to: {raw_path}")

    print(f"  Status: {result['status']}")
    print(f"  Bytes in:  {result['bytes_in']}")
    print(f"  Bytes out: {result['bytes_out']}")
    if result.get("recovery_embedded"):
        print(f"  Recovery: Embedded ({result['recovery_size']} bytes)")
    print(f"  Done. Your abomination awaits at: {args.output}")


def cmd_define(args, custom_mgr):
    ext = args.extension.upper()

    if args.from_yaml:
        custom_mgr.define_from_yaml(ext, args.from_yaml)
        print(f"✓ Format .{ext} defined from {args.from_yaml}")
    elif args.interactive:
        custom_mgr.define_interactive(ext)
    else:
        # Quick define from CLI flags
        custom_mgr.define_quick(
            ext=ext,
            header_hex=args.header,
            header_size=args.header_size,
            footer_hex=args.footer,
            compression=args.compression or "none",
        )
        print(f"✓ Format .{ext} defined")

    print(f"  Use it: frankenfile convert input.txt output.{ext.lower()}")


def cmd_formats(args, registry):
    print("⚡ FRANKENFILE — Known Formats\n")

    if not args.custom_only:
        print("═══ Built-in Formats ═══")
        for ext, fmt in sorted(registry.builtin_formats.items()):
            compression = "compressed" if fmt.get("compressed") else "uncompressed"
            print(f"  .{ext:8s}  {fmt.get('category', '?'):12s}  {compression}")

    if not args.builtin_only:
        custom = registry.custom_formats
        if custom:
            print("\n═══ Custom Formats ═══")
            for ext, fmt in sorted(custom.items()):
                comp = fmt.get("compression", "none")
                ver = fmt.get("version", 1)
                print(f"  .{ext:8s}  custom  v{ver}  compression={comp}")
        elif not args.custom_only:
            print("\n  No custom formats defined. Use 'frankenfile define' to create one.")


def cmd_inspect(args, converter, registry):
    if not os.path.exists(args.file):
        print(f"Error: File '{args.file}' not found.")
        sys.exit(1)

    ext = os.path.splitext(args.file)[1].lstrip(".").upper()
    print(f"⚡ FRANKENFILE — Inspecting: {args.file}\n")

    with open(args.file, "rb") as f:
        data = f.read()

    print(f"  Extension:  .{ext}")
    print(f"  Size:       {len(data)} bytes")
    print(f"  First 32:   {data[:32].hex(' ')}")

    # Check for recovery stack — strip format first
    from core.recovery import RecoveryStack
    fmt = registry.get_format(ext)
    payload = data
    if fmt and not fmt.get("custom") and fmt.get("strip"):
        payload, _ = fmt["strip"](data)
    
    stack = RecoveryStack.scan(payload)
    if stack.frames:
        print(f"\n  Recovery Stack ({len(stack.frames)} frames):")
        for i, frame in enumerate(stack.frames):
            print(f"    [{i}] Format: .{frame['format']}  "
                  f"Header: {frame.get('header_size', '?')} bytes  "
                  f"Compressed: {frame.get('compressed', False)}")
    else:
        print(f"\n  No recovery stack found.")


def cmd_spec(args, registry, custom_mgr):
    ext = args.extension.upper()
    fmt = registry.get_format(ext)
    if not fmt:
        print(f"Error: Unknown format .{ext}")
        sys.exit(1)

    spec = custom_mgr.generate_spec(ext, fmt)

    if args.output:
        with open(args.output, "w") as f:
            f.write(spec)
        print(f"✓ Spec written to {args.output}")
    else:
        print(spec)


def cmd_undefine(args, custom_mgr):
    ext = args.extension.upper()
    custom_mgr.undefine(ext)
    print(f"✓ Format .{ext} removed")


if __name__ == "__main__":
    main()
