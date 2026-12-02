"""Public API for punycode_domain_lib.

Only the names listed in ``__all__`` are considered stable.
"""

from .core import (
    DecodeError,
    decode_domain,
    decode_label,
    is_ace_label,
)

__all__ = [
    "DecodeError",
    "decode_domain",
    "decode_label",
    "is_ace_label",
]
