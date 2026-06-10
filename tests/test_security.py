"""Tests for password hashing/verification."""

import pytest

from utils.security import hash_password, verify_password


def test_hash_and_verify():
    h = hash_password("s3cret")
    assert verify_password("s3cret", h)
    assert not verify_password("wrong", h)


def test_hashes_are_salted():
    assert hash_password("same") != hash_password("same")


def test_empty_password_rejected():
    with pytest.raises(ValueError):
        hash_password("")


def test_malformed_stored_hash():
    assert not verify_password("x", "not-a-valid-hash")
