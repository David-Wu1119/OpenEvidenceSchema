from __future__ import annotations

import base64
from dataclasses import dataclass
from typing import Protocol

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature, encode_dss_signature

from .errors import CanonicalizationError


class Signer(Protocol):
    algorithm: str

    def sign(self, hash_hex: str) -> bytes:
        ...


def _coerce_private_key(key: bytes | str | object):
    if isinstance(key, str):
        key = key.encode("utf-8")
    if isinstance(key, bytes):
        return serialization.load_pem_private_key(key, password=None)
    return key


def _coerce_public_key(key: bytes | str | object):
    if isinstance(key, str):
        key = key.encode("utf-8")
    if isinstance(key, bytes):
        return serialization.load_pem_public_key(key)
    return key


def _hash_input(hash_hex: str) -> bytes:
    if not isinstance(hash_hex, str) or len(hash_hex) != 64:
        raise CanonicalizationError("hash_hex must be a 64-character lowercase hex string")
    return hash_hex.encode("utf-8")


@dataclass(frozen=True)
class Ed25519Signer:
    private_key: ed25519.Ed25519PrivateKey
    algorithm: str = "Ed25519"

    def __init__(self, private_key: bytes | str | ed25519.Ed25519PrivateKey):
        key = _coerce_private_key(private_key)
        if not isinstance(key, ed25519.Ed25519PrivateKey):
            raise TypeError("Ed25519Signer requires an Ed25519 private key")
        object.__setattr__(self, "private_key", key)

    def sign(self, hash_hex: str) -> bytes:
        return self.private_key.sign(_hash_input(hash_hex))


@dataclass(frozen=True)
class RS256Signer:
    private_key: rsa.RSAPrivateKey
    algorithm: str = "RS256"

    def __init__(self, private_key: bytes | str | rsa.RSAPrivateKey):
        key = _coerce_private_key(private_key)
        if not isinstance(key, rsa.RSAPrivateKey):
            raise TypeError("RS256Signer requires an RSA private key")
        object.__setattr__(self, "private_key", key)

    def sign(self, hash_hex: str) -> bytes:
        return self.private_key.sign(
            _hash_input(hash_hex),
            padding.PKCS1v15(),
            hashes.SHA256(),
        )


@dataclass(frozen=True)
class ES256Signer:
    private_key: ec.EllipticCurvePrivateKey
    algorithm: str = "ES256"

    def __init__(self, private_key: bytes | str | ec.EllipticCurvePrivateKey):
        key = _coerce_private_key(private_key)
        if not isinstance(key, ec.EllipticCurvePrivateKey):
            raise TypeError("ES256Signer requires an EC private key")
        object.__setattr__(self, "private_key", key)

    def sign(self, hash_hex: str) -> bytes:
        der_signature = self.private_key.sign(_hash_input(hash_hex), ec.ECDSA(hashes.SHA256()))
        r, s = decode_dss_signature(der_signature)
        return r.to_bytes(32, "big") + s.to_bytes(32, "big")


def verify_signature(
    *,
    algorithm: str,
    public_key: bytes | str | object,
    hash_hex: str,
    signature: str | bytes,
) -> None:
    key = _coerce_public_key(public_key)
    raw_signature = base64.b64decode(signature) if isinstance(signature, str) else signature
    message = _hash_input(hash_hex)

    if algorithm == "Ed25519":
        if not isinstance(key, ed25519.Ed25519PublicKey):
            raise TypeError("Ed25519 verification requires an Ed25519 public key")
        key.verify(raw_signature, message)
        return
    if algorithm == "RS256":
        key.verify(raw_signature, message, padding.PKCS1v15(), hashes.SHA256())
        return
    if algorithm == "ES256":
        if len(raw_signature) != 64:
            raise InvalidSignature("ES256 signatures must be 64-byte IEEE P1363 values")
        r = int.from_bytes(raw_signature[:32], "big")
        s = int.from_bytes(raw_signature[32:], "big")
        der_signature = encode_dss_signature(r, s)
        key.verify(der_signature, message, ec.ECDSA(hashes.SHA256()))
        return
    raise CanonicalizationError(f"unsupported signature algorithm: {algorithm}")
