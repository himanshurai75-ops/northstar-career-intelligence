"""Northstar v1.0. Update only known source versions in the parent installation."""
from pathlib import Path
import hashlib
import os
import tempfile

OLD = {
    "api/account.js": "2266834f418c5f375339fdece397340afd67c79c",
    "matching.py": "5ba09000e8719693fb0e6d8e13281a63e606efc5",
    "api/private.py": "327ac8d41cc3d8ceaa97603651fd0bb15023be4f",
    "analytics.py": "7c768b8a30392c80867bd640242be7e9edaf25c3",
    "api/desk.js": "f3ba10d3f3a02f0a7f6af9cc9e145525b339aa3f",
    "discovery.py": "998d0012ebe8ec72c7f8a60a6ff4febad08a647e"
}
NEW = {
    "discovery.py": "8d8da10ae205f26d21249d222d16d7567f25d728",
    "priority.py": "8db730c0dcfb02863606f4c2318beeabbf29ef3c",
    "matching.py": "b8e3cc476e3c747c288c92a390be063a8b77c848",
    "api/private.py": "9c8ae2c220235f3a3ee08805b0c4257f0e317dbd",
    "analytics.py": "99df33c966729d64a480ec1f705fa70528a5cf24",
    "api/desk.js": "99ff236c617f0c907ad6acdc8362139d0304f010",
    "api/account.js": "e1f05bbfb8344c1cce894ada3b71d8170ca1f93a"
}


def blob(data):
    if data is None:
        return None
    data = data.replace(b'\r\n', b'\n')
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def read(root, name):
    p = root / name
    if p.resolve() != p.absolute():
        raise ValueError('Linked path: ' + name)
    return p.read_bytes() if p.exists() else None


def put(path, data):
    if data is None:
        path.unlink(missing_ok=True)
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        f.write(data)
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def update(repo, restore=False):
    root = repo.parent
    live = root / 'backend/northstar'
    source = repo / 'backend/northstar'
    backup = root / '.local' / 'phase1-before-e18dd92'
    if not (root / 'northstar_desktop.py').is_file() or not (root / '.local').is_dir():
        raise ValueError('Expected the repository inside your working Northstar-Platform folder.')
    if backup.resolve() != backup.absolute():
        raise ValueError('Unexpected backup path.')
    before, after = {}, {}
    for name, expected in NEW.items():
        before[name] = read(live, name)
        after[name] = read(backup if restore else source, name)
        if blob(after[name]) != (OLD.get(name) if restore else expected):
            raise ValueError('Unexpected source or backup: ' + name)
        if blob(before[name]) not in (OLD.get(name), expected):
            raise ValueError('Local changes detected in ' + name + '. No changes made.')
    changes = [n for n in NEW if blob(before[n]) != blob(after[n])]
    if not changes:
        print('Already at requested version.')
        return
    if not restore:
        for name in OLD:
            path = backup / name
            if not path.exists() and blob(before[name]) == OLD[name]:
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open('xb') as out:
                    out.write(before[name])
            if blob(read(backup, name)) != OLD[name]:
                raise ValueError('Original backup unavailable: ' + name)
    done = []
    try:
        for name in changes:
            if read(live,name) != before[name]:
                raise ValueError('File changed during update: ' + name)
            put(live / name, after[name])
            done.append(name)
            if read(live,name) != after[name]:
                raise ValueError('Verification failed: ' + name)
    except BaseException:
        for name in reversed(done):
            put(live / name, before[name])
        raise
    print('Original files restored.' if restore else 'Phase 1 installed. Backup: ' + str(backup))
    print('Restart Windows, then open Northstar as usual.')


if __name__ == '__main__':
    choice = input('Type INSTALL to update or RESTORE to undo. Enter cancels: ').strip().upper()
    if choice in ('INSTALL','RESTORE'):
        try:
            update(Path(__file__).resolve().parent, choice == 'RESTORE')
        except (ValueError,OSError) as error:
            print('Stopped:', error)
            raise SystemExit(1)
    else:
        print('Cancelled.')
