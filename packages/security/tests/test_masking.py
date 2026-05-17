from replay.security.masking import SecretMasker


def test_mask_openai_key() -> None:
    masker = SecretMasker()
    result = masker.mask("key: sk-abcdefghijklmnopqrstuvwxyz")
    assert "[REDACTED:api_key]" in result
    assert "sk-abc" not in result


def test_mask_jwt() -> None:
    masker = SecretMasker()
    jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ1c2VyIn0.signature"
    result = masker.mask(jwt)
    assert "[REDACTED:jwt]" in result


def test_mask_email() -> None:
    masker = SecretMasker()
    result = masker.mask("contact user@example.com for info")
    assert "[REDACTED:email]" in result
    assert "user@example.com" not in result


def test_mask_dict_recursively() -> None:
    masker = SecretMasker()
    data = {"api_key": "sk-" + "x" * 25, "nested": {"token": "sk-" + "y" * 25}}
    result = masker.mask_dict(data)
    assert "[REDACTED:api_key]" in result["api_key"]
    assert "[REDACTED:api_key]" in result["nested"]["token"]


def test_normal_text_passes_through() -> None:
    masker = SecretMasker()
    text = "Hello, world! This is a normal message."
    assert masker.mask(text) == text


def test_bearer_token_masked() -> None:
    masker = SecretMasker()
    result = masker.mask("Authorization: Bearer mytoken123abc")
    assert "[REDACTED:token]" in result
