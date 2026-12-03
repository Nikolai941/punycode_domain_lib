# punycode_domain_lib

Decode internationalized domain names from ACE (`xn--`) form to Unicode.

```python
from punycode_domain_lib import decode_domain, decode_label, DecodeError

decode_domain("xn--bcher-kva.example")   # 'bücher.example'
decode_label("xn--bcher-kva")            # 'bücher'
decode_label("example")                  # 'example' (unchanged)

try:
    decode_label("xn--!")
except DecodeError as exc:
    print(exc)
```

## Why this exists

Python's standard library ships `encodings.idna` and `codecs`, but neither
exposes a clean "decode one DNS label" function. `str.encode("idna")` and
`str.decode("idna")` go through the full IDNA2003 nameprep pipeline, which
applies case folding and stringprep to the *whole* name and rejects labels
that the DNS itself considers perfectly legal. If you have already-validated
domain names and just want the Punycode step, that pipeline is the wrong
tool: it will silently transform input you did not ask it to touch.

This library implements only the RFC 3492 codec plus the RFC 5891 `xn--`
wrapper. It does not do nameprep, NFC normalization, case folding, or bidi
checking. The trade-off is explicit: you get a small, predictable function
that decodes exactly what you give it, and you are responsible for any
Unicode-level policy on top.

## What it does not do

- No encoding. Encoding requires IDNA2008 registration policy (which
  characters a registry accepts), which is a policy decision, not a codec.
- No normalization or case folding of the decoded output. `decode_label`
  lowercases the ACE payload before decoding, because RFC 3492 defines the
  digits as case-insensitive, but it does not touch the resulting Unicode.
- No validation of the non-ACE labels in a domain. They are passed through
  verbatim.

## The awkward edge

`decode_domain` splits on `.` and decodes each label independently. A
trailing dot is preserved (so `"example.org."` stays fully qualified), and
empty labels in the middle of a name such as `"a..b"` are kept as empty
strings rather than rejected. The DNS wire format allows both, and rejecting
them here would surprise callers who already validated their input upstream.
If you need stricter checking, do it before calling this library.

## API

- `decode_domain(domain: str) -> str` — decode every `xn--` label in a
  dot-separated name. Raises `DecodeError` on malformed ACE.
- `decode_label(label: str) -> str` — decode a single label. Non-ACE labels
  are returned unchanged. Raises `DecodeError` on malformed ACE or on a
  decoded label longer than 63 octets.
- `is_ace_label(label: str) -> bool` — syntactic `xn--` check only.
- `DecodeError` — subclass of `ValueError`.

## Tests

```
PYTHONPATH=src python -m unittest discover -s tests
```
