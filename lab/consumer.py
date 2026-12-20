"""Fixed synthetic consumer. Only a private pipe receives the comparison digest."""

import hashlib
import json
import os
import sys

keys = {"DEMO_TOKEN", "DEMO_MESSAGE"}
# Python may set LC_CTYPE during interpreter startup.
if set(os.environ) - {"LC_CTYPE"} != keys or os.getuid() != 65534:
    sys.exit(1)
# The broker has a live token in this directory. The consumer must lack access.
try:
    os.stat("/private/lease")
except PermissionError:
    pass
else:
    sys.exit(2)
values = {key: os.environ[key] for key in keys}
print(hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest())
