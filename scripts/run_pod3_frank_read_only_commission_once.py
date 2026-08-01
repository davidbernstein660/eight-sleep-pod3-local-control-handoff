#!/usr/bin/env python3
"""Hard-retired predecessor to the installed command-14 transaction.

Git history retains the former implementation. This file intentionally keeps
only an argument gate and a fixed retirement result so no historical token can
reach platform, repository, identity, network, service, or hardware access.
"""

from __future__ import annotations

import sys
from typing import Final, Sequence


EXECUTE_TOKEN: Final = (
    "--execute-one-reviewed-frank-read-only-commission"
)
RETIREMENT_STATUS: Final = (
    "FRANK_COMMISSION_RUNNER_STATUS="
    "retired-use-installed-command14-path"
)


def main(argv: Sequence[str]) -> int:
    if len(argv) != 2 or argv[1] != EXECUTE_TOKEN:
        print(
            "usage: run_pod3_frank_read_only_commission_once.py "
            + EXECUTE_TOKEN,
            file=sys.stderr,
        )
        return 64
    print(RETIREMENT_STATUS, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
