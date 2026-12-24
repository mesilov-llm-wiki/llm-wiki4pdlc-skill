"""Shared entry point: report an absent or incompatible base kit as a tool error."""
from __future__ import annotations

import sys


def run(command: str) -> int:
    from _pdlc_base import BaseKitError

    try:
        if command == 'trace':
            from _pdlc_trace import main_trace as main
        elif command == 'doctor':
            from _pdlc_doctor import main_doctor as main
        elif command == 'lint':
            from _pdlc_lint import main_lint as main
        elif command == 'status':
            from _pdlc_lint import main_status as main
        else:
            raise ValueError(command)
    except BaseKitError as error:
        print(f'Ошибка wiki-pdlc: {error}', file=sys.stderr)
        return 2
    return main()
