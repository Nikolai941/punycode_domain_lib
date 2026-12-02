"""Decode internationalized domain names from ACE (Punycode) to Unicode.

The implementation follows RFC 3492 for the Punycode algorithm itself and
RFC 5891 for the DNS wrapper (the ``xn--`` ACE prefix). Only the decoding
direction is implemented; encoding is deliberately out of scope because it
requires IDNA2008 registration policy (which characters a registry accepts)
and that is a policy decision, not a codec one.

Design decision: this module never performs IDNA mapping, normalization, or
validation beyond what the Punycode codec needs. ``decode_domain`` splits on
dots, decodes ACE labels, and passes every other label through verbatim.
That means ``decode_domain("XN--BCHER-KVA.example")`` returns
``"bcher-kva.example"`` unchanged for the non-ACE label and ``"bücher"`` for
the ACE one. Case folding, NFC normalization, and bidi checks are the
caller's job. Mixing them in here would make the function's contract
impossible to describe in one sentence.
"""

from __future__ import annotations

__all__ = [
    "DecodeError",
    "decode_domain",
    "decode_label",
    "is_ace_label",
]

# RFC 3492 section 5: the ACE prefix is case-insensitive on input.
_ACE_PREFIX = "xn--"

# RFC 3492 section 5 parameters.
_BASE = 36
_TMIN = 1
_TMAX = 26
_SKEW = 38
_DAMP = 700
_INITIAL_BIAS = 72
_INITIAL_N = 128

# A domain name is at most 255 octets on the wire, and a label at most 63.
# We enforce the label limit on decoded output because that is what the
# DNS actually carries; enforcing it on the ACE form would reject valid
# Unicode labels whose ACE form is longer than the Unicode form.
_MAX_LABEL_LENGTH = 63


def _adapt(delta: int, numpoints: int, firsttime: bool) -> int:
    """Bias adaptation from RFC 3492 section 6.1.

    ``delta`` is the number of code points consumed so far, ``numpoints``
    the number of code points in the current label. The ``firsttime`` flag
    selects the different initial divisor used for the first delta.
    """
    if firsttime:
        delta //= _DAMP
    else:
        delta //= 2
    delta += delta // numpoints
    k = 0
    while delta > ((_BASE - _TMIN) * _TMAX) // 2:
        delta //= _BASE - _TMIN
        k += _BASE
    return k + (((_BASE - _TMIN + 1) * delta) // (delta + _SKEW))


def _digit_value(ch: str) -> int:
    """Map a Punycode basic code point to its digit value, or -1.

    RFC 3492 section 5 defines digits as ``a``-``z`` (0-25) and ``0``-``9``
    (26-35). Input is case-insensitive.
    """
    if "a" <= ch <= "z":
        return ord(ch) - ord("a")
    if "A" <= ch <= "Z":
        return ord(ch) - ord("A")
    if "0" <= ch <= "9":
        return ord(ch) - ord("0") + 26
    return -1


def _encode_digit(value: int) -> str:
    """Inverse of :func:`_digit_value` for values in [0, 35]."""
    if value < 26:
        return chr(ord("a") + value)
    return chr(ord("0") + value - 26)


class DecodeError(ValueError):
    """Raised when a label or domain is not valid ACE/Punycode.

    Subclasses :class:`ValueError` so callers that already guard with
    ``except ValueError`` keep working.
    """


def is_ace_label(label: str) -> bool:
    """Return True if ``label`` starts with the case-insensitive ``xn--`` prefix.

    This is a syntactic check only; it says nothing about whether the
    remainder decodes. Use :func:`decode_label` to find that out.
    """
    if not isinstance(label, str):
        return False
    return label[:4].lower() == _ACE_PREFIX


def _decode_punycode(payload: str) -> str:
    """Decode the part of an ACE label after ``xn--``.

    ``payload`` must already be lowercased and stripped of the prefix.
    Raises :class:`DecodeError` on any malformed input.
    """
    if not payload:
        raise DecodeError("empty Punycode payload")

    # The basic code points are everything before the last delimiter. If
    # there is no delimiter, there are no basic code points and the whole
    # payload is the extended part.
    last_delim = payload.rfind("-")
    if last_delim == -1:
        basic = ""
        extended = payload
    else:
        basic = payload[:last_delim]
        extended = payload[last_delim + 1:]

    output = list(basic)
    n = _INITIAL_N
    i = 0
    bias = _INITIAL_BIAS

    pos = 0
    length = len(extended)
    while pos < length:
        oldi = i
        w = 1
        k = _BASE
        while True:
            if pos >= length:
                raise DecodeError("truncated Punycode sequence")
            digit = _digit_value(extended[pos])
            pos += 1
            if digit < 0:
                raise DecodeError(
                    "invalid Punycode digit %r" % extended[pos - 1]
                )
            if digit > (0x7FFFFFFF - i) // w:
                raise DecodeError("Punycode integer overflow")
            i += digit * w
            t = _TMIN if k <= bias else (_TMAX if k >= bias + _TMAX else k - bias)
            if digit < t:
                break
            if w > 0x7FFFFFFF // (_BASE - t):
                raise DecodeError("Punycode integer overflow")
            w *= _BASE - t
            k += _BASE
        bias = _adapt(i - oldi, len(output) + 1, oldi == 0)
        if i // (len(output) + 1) > 0x10FFFF - n:
            raise DecodeError("Punycode code point out of range")
        n += i // (len(output) + 1)
        i %= len(output) + 1
        if n > 0x10FFFF:
            raise DecodeError("Punycode code point out of range")
        if 0xD800 <= n <= 0xDFFF:
            raise DecodeError("Punycode code point is a surrogate")
        output.insert(i, chr(n))
        i += 1

    return "".join(output)


def decode_label(label: str) -> str:
    """Decode a single ACE label to its Unicode form.

    If ``label`` does not begin with ``xn--`` it is returned unchanged.
    This mirrors the DNS rule that non-ACE labels are already in their
    wire form and must not be touched.

    Raises :class:`DecodeError` if the label starts with ``xn--`` but the
    remainder is not valid Punycode, or if the decoded label exceeds the
    63-octet DNS label limit.
    """
    if not isinstance(label, str):
        raise DecodeError("label must be a str")
    if not is_ace_label(label):
        return label
    payload = label[4:].lower()
    decoded = _decode_punycode(payload)
    if len(decoded.encode("utf-8")) > _MAX_LABEL_LENGTH:
        raise DecodeError("decoded label exceeds 63 octets")
    return decoded


def decode_domain(domain: str) -> str:
    """Decode an internationalized domain name from ACE to Unicode.

    Splits ``domain`` on ``.`` and decodes each label. A trailing dot is
    preserved so that fully-qualified names round-trip. Empty labels in
    the middle of the name (``"a..b"``) are kept as empty strings rather
    than rejected: the DNS wire format allows them and rejecting them
    here would surprise callers who pass already-validated names.

    Raises :class:`DecodeError` if any label is malformed ACE.
    """
    if not isinstance(domain, str):
        raise DecodeError("domain must be a str")
    if domain == "":
        return ""
    labels = domain.split(".")
    decoded = [decode_label(lbl) for lbl in labels]
    return ".".join(decoded)
