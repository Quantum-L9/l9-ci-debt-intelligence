from __future__ import annotations

import base64
import tempfile
import unittest
from pathlib import Path

from l9_debt_intelligence.publication.crypto import (
    DetachedSignature,
    generate_keypair,
    sign_digest,
    verify_digest,
)
from l9_debt_intelligence.publication.errors import (
    SignatureVerificationError,
)

_DIGEST = "a" * 64


def _signed(root: Path) -> DetachedSignature:
    private = root / "private.pem"
    generate_keypair(private_key_path=private, public_key_path=root / "public.pem")
    return sign_digest(_DIGEST, private)


class CryptoTests(unittest.TestCase):
    def test_sign_and_verify_digest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            private = root / "private.pem"
            public = root / "public.pem"
            generate_keypair(
                private_key_path=private,
                public_key_path=public,
            )
            signature = sign_digest(
                "a" * 64,
                private,
            )
            verify_digest(
                digest_hex="a" * 64,
                signature=signature.signature,
                public_key=signature.public_key,
            )
            with self.assertRaises(SignatureVerificationError):
                verify_digest(
                    digest_hex="b" * 64,
                    signature=signature.signature,
                    public_key=signature.public_key,
                )

    def test_every_wrong_or_malformed_input_is_a_failed_verification(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            signed = _signed(root / "signer")
            other = _signed(root / "other")
        good = {
            "digest_hex": _DIGEST,
            "signature": signed.signature,
            "public_key": signed.public_key,
        }
        verify_digest(**good)
        short = base64.b64encode(b"x" * 10).decode("ascii")
        for field, value in (
            ("public_key", other.public_key),
            ("public_key", short),
            ("public_key", "not-base64"),
            ("signature", ""),
            ("signature", short),
            ("signature", "abc"),
            ("signature", "\u00e9"),
            ("digest_hex", "b" * 64),
            ("digest_hex", "zz"),
        ):
            with (
                self.subTest(field=field, value=value),
                self.assertRaises(SignatureVerificationError),
            ):
                verify_digest(**{**good, field: value})

    def test_a_caller_defect_is_not_reported_as_a_bad_signature(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            signed = _signed(Path(directory))
        with self.assertRaises(AttributeError):
            verify_digest(
                digest_hex=_DIGEST,
                signature=None,  # type: ignore[arg-type]
                public_key=signed.public_key,
            )


if __name__ == "__main__":
    unittest.main()
