from app.core.security import hash_password, hash_token, new_session_token, verify_password


def test_password_hash_and_verify() -> None:
    encoded = hash_password("StrongPassword9")
    assert encoded != "StrongPassword9" and verify_password(encoded, "StrongPassword9")
    assert not verify_password(encoded, "wrong")
def test_session_tokens_are_random_and_hashable() -> None:
    first, second = new_session_token(), new_session_token()
    assert first != second and len(hash_token(first)) == 64
