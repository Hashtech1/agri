"""Password rules. The server is the authority. The web form shows the same rules live."""
from __future__ import annotations

MAX_LENGTH = 128

# A short blocklist of passwords that satisfy the character rules but are trivially guessed.
COMMON = {
    "password1!", "password123!", "password@123", "p@ssw0rd", "p@ssw0rd!", "p@ssword1", "passw0rd!",
    "welcome1!", "welcome@123", "welcome123!", "qwerty123!", "qwerty@123", "admin@123", "admin123!",
    "abc12345!", "abcd@1234", "letmein1!", "iloveyou1!", "changeme1!", "agriculture1!", "farmer@123",
    "12345678a!", "123456789a!", "test@1234", "user@1234", "pa$$w0rd", "pa$$word1",
}


def check_password(password: str, min_length: int = 8, email: str = "", name: str = "") -> dict:
    """Return {"valid", "rules", "problems"}.

    rules    : the five visible rules, each with id, label and whether it is met
    problems : short human phrases for everything that failed, including extra checks
    """
    password = password or ""
    rules = [
        {"id": "length", "label": f"At least {min_length} characters", "short": f"at least {min_length} characters",
         "met": len(password) >= min_length},
        {"id": "upper", "label": "An uppercase letter (A to Z)", "short": "an uppercase letter",
         "met": any(c.isupper() for c in password)},
        {"id": "lower", "label": "A lowercase letter (a to z)", "short": "a lowercase letter",
         "met": any(c.islower() for c in password)},
        {"id": "digit", "label": "A number (0 to 9)", "short": "a number",
         "met": any(c.isascii() and c.isdigit() for c in password)},
        {"id": "symbol", "label": "A symbol (for example ! @ # $ %)", "short": "a symbol",
         "met": any(not c.isalnum() and not c.isspace() for c in password)},
    ]
    problems = [r["short"] for r in rules if not r["met"]]

    extra = []
    if len(password) > MAX_LENGTH:
        extra.append(f"no more than {MAX_LENGTH} characters")
    local = (email or "").split("@")[0].lower()
    if len(local) >= 3 and local in password.lower():
        extra.append("not contain your email name")
    if password.lower() in COMMON:
        extra.append("not be a commonly used password")

    return {
        "valid": not problems and not extra,
        "rules": [{k: r[k] for k in ("id", "label", "met")} for r in rules],
        "problems": problems,
        "extra_problems": extra,
    }


def describe_problems(result: dict) -> str:
    """One sentence for an error message."""
    items = result["problems"] + result["extra_problems"]
    if not items:
        return ""
    if len(items) == 1:
        return f"Password must include {items[0]}." if result["problems"] else f"Password must {items[0]}."
    return "Password must meet every rule in the checklist."
