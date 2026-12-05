"""Allow disposable CLI operations to unwind on a catchable SIGTERM."""
import signal


class TerminationRequested(KeyboardInterrupt):
    """A single SIGTERM received at a command-line entry point."""


def interruptible_cli(operation):
    def request_termination(signum, _frame):
        # A repeated SIGTERM must not interrupt cleanup already in progress.
        signal.signal(signum, signal.SIG_IGN)
        raise TerminationRequested

    previous = signal.signal(signal.SIGTERM, request_termination)
    try:
        return operation()
    except TerminationRequested:
        return 128 + int(signal.SIGTERM)
    finally:
        signal.signal(signal.SIGTERM, previous)
