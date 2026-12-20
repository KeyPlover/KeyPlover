"""Offline authenticator. The shared socket only verifies and consumes codes."""

import hmac
import secrets
import struct
import sys
import time
from pathlib import Path

from lab.channel import USERS, listen


def totp(seed, now):
    mac = hmac.digest(seed, struct.pack(">Q", int(now) // 30), "sha1")
    offset = mac[-1] & 15
    value = int.from_bytes(mac[offset : offset + 4], "big") & 0x7FFFFFFF
    return f"{value % 1000000:06d}"


class Custodian:
    def __init__(self, home=Path("/tmp")):
        self.home = home
        self.used = {}
        self.attempts = {}

    def verify(self, user, code):
        if user not in USERS:
            return {"ok": False}
        now = int(time.time())
        step = now // 30
        attempts = [t for t in self.attempts.get(user, []) if t > now - 60]
        if len(attempts) >= 5 or self.used.get(user, -1) >= step:
            return {"ok": False}
        self.attempts[user] = [*attempts, now]
        if type(code) is not str or not hmac.compare_digest(
            code.encode(), totp((self.home / user).read_bytes(), now).encode()
        ):
            return {"ok": False}
        self.used[user] = step
        self.attempts[user] = []
        return {"ok": True}


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] in USERS:
        print(totp((Path("/tmp") / sys.argv[1]).read_bytes(), time.time()))
    else:
        for name in USERS:
            with (Path("/tmp") / name).open("xb") as file:
                file.write(secrets.token_bytes(20))
        listen(Custodian().verify)
