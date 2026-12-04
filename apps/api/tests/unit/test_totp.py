"""TOTP against the RFC 6238 reference values, replay protection and recovery codes."""

from app.core import totp

# RFC 6238 appendix B, SHA-1 key "12345678901234567890" (base32 below); 6-digit truncation.
RFC_SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"


def test_rfc_6238_reference_values() -> None:
    assert totp.code_for(RFC_SECRET, now=59) == "287082"
    assert totp.code_for(RFC_SECRET, now=1111111109) == "081804"
    assert totp.code_for(RFC_SECRET, now=2000000000) == "279037"


def test_verify_allows_one_step_of_drift_and_no_replays() -> None:
    now = 1_800_000_000.0
    code = totp.code_for(RFC_SECRET, now=now)
    step = totp.verify(RFC_SECRET, code, last_step=None, now=now)
    assert step == totp.current_step(now)
    assert totp.verify(RFC_SECRET, code, last_step=step, now=now) is None  # used already
    previous = totp.code_for(RFC_SECRET, now=now - 30)
    assert totp.verify(RFC_SECRET, previous, last_step=None, now=now) is not None
    stale = totp.code_for(RFC_SECRET, now=now - 90)
    assert totp.verify(RFC_SECRET, stale, last_step=None, now=now) is None
    assert totp.verify(RFC_SECRET, "12345", last_step=None, now=now) is None
    assert totp.verify(RFC_SECRET, "abcdef", last_step=None, now=now) is None
    spaced = f"{code[:3]} {code[3:]}"
    assert totp.verify(RFC_SECRET, spaced, last_step=None, now=now) is not None


def test_secrets_uris_and_recovery_codes() -> None:
    secret = totp.generate_secret()
    assert len(secret) == 32
    assert secret != totp.generate_secret()
    uri = totp.provisioning_uri(secret, account="ada@example.com", issuer="NEXUS AI")
    assert uri.startswith("otpauth://totp/NEXUS%20AI:ada@example.com?secret=")
    assert "issuer=NEXUS+AI" in uri

    codes = totp.generate_recovery_codes()
    assert len(codes) == 10
    assert len(set(codes)) == 10
    assert all(totp.looks_like_recovery_code(c) for c in codes)
    assert totp.hash_recovery_code(codes[0].upper().replace("-", " ")) == totp.hash_recovery_code(
        codes[0]
    )
    assert not totp.looks_like_recovery_code("123456")
