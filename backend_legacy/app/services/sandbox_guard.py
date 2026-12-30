import hashlib

MAX_SANDBOX_BYTES = 10 * 1024 * 1024  # 10 MB
BLOCKED_EXTENSIONS = {'.exe', '.bat', '.cmd', '.msi', '.ps1', '.vbs', '.js'}


def validate_sandbox_upload(filename: str, payload: bytes) -> tuple[bool, str, str]:
    """Validate file size and extension, returning (ok, message, sha256)."""
    if not payload or len(payload) > MAX_SANDBOX_BYTES:
        return False, 'File is empty or exceeds 10 MB limit', ''
    lower = (filename or '').lower()
    if any(lower.endswith(ext) for ext in BLOCKED_EXTENSIONS):
        return False, 'Executable file type is blocked from direct upload', ''
    digest = hashlib.sha256(payload).hexdigest()
    return True, 'ok', digest
