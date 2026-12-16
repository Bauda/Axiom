"""Bound the wall time of one reserved request, including blocked DNS or TLS calls."""

import json
import multiprocessing
import time

from . import providers
from .providers import MAX_REPLY, ProviderError


def _send(request, output):
    # The child has no ledger access through its arguments. Suppress response bodies
    # and exception strings even if a transport fails before returning a status code.
    try:
        body = providers._post_once(request)
        raw = json.dumps(body, allow_nan=False).encode()
        if len(raw) < len(output):
            output.value = raw
    except Exception:
        return


def bounded(request):
    end = time.monotonic() + request.timeout
    context = multiprocessing.get_context("spawn")
    output = context.RawArray("c", MAX_REPLY + 1)
    child = context.Process(target=_send, args=(request, output), daemon=True)
    child.start()
    try:
        child.join(max(0, end - time.monotonic()))
        if child.is_alive():
            child.kill()
            child.join(5)
            raise ProviderError("transport deadline, reservation retained")
        if child.exitcode or not output.value:
            raise ProviderError("no valid response, reservation retained")
        try:
            return json.loads(output.value)
        except (ValueError, RecursionError):
            raise ProviderError("malformed receipt") from None
    finally:
        if child.is_alive():
            child.kill()
            child.join()
        child.close()
