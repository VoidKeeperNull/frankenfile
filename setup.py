#!/usr/bin/env python3
"""
Frankenfile setup — install with: pip install -e .
Then use: frankenfile convert input.wav output.bmp
"""

from setuptools import setup, find_packages

setup(
    name="frankenfile",
    version="1.0.0",
    description="Brute-force file format converter. Rips headers off files and stitches on new ones.",
    author="FRANKENFILE",
    packages=find_packages(),
    py_modules=["frankenfile"],
    entry_points={
        "console_scripts": [
            "frankenfile=frankenfile:main",
        ],
    },
    install_requires=[
        "cryptography>=3.0",
    ],
    extras_require={
        "full": ["pyyaml", "lz4"],
    },
    python_requires=">=3.10",
)
