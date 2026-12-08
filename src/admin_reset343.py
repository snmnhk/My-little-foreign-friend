"""Local profile backup and atomic replacement, called only after explicit voice consent."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
import uuid

def commit_reset(path, new_profile):
    path = Path(path)
    original = path.read_bytes() if path.exists() else None
    # Validate both snapshots before touching the active profile.
    if original is not None:
        json.loads(original.decode('utf-8'))
    replacement = (json.dumps(new_profile, ensure_ascii=True) + '\n').encode('utf-8')
    json.loads(replacement)
    backups = path.parent / 'admin-reset-backups'
    backups.mkdir(mode=0o700, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    backup = backups / ('profile-before-reset-' + stamp + '-' + uuid.uuid4().hex[:8] + '.json')
    content = original if original is not None else b'null\n'
    with backup.open('xb') as stream:
        if os.name != 'nt':
            os.chmod(backup, 0o600)
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())
    temporary = None
    try:
        fd, temporary = tempfile.mkstemp(prefix='.profile-reset-', suffix='.tmp', dir=path.parent)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(replacement)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            Path(temporary).unlink(missing_ok=True)
    return str(backup)
