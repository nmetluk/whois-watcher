"""Linux target child barrier: persist ownership BEFORE allowing exec/side effects."""

from __future__ import annotations

import dataclasses
import os
import resource
import sys
import time
from pathlib import Path

from scripts.release_lib.contracts import ReleaseError, require
from scripts.release_lib.state import Child, Store, atomic, process_identity


class Runner:
    def __init__(self, store: Store, run: str) -> None:
        self.store, self.run = store, run

    def execute(
        self,
        args: list[str],
        operation: str,
        timeout: int,
        *,
        stdin: Path | None = None,
        container: str | None = None,
        env: dict[str, str] | None = None,
        stdout: Path | None = None,
        limit: int = 16 * 1024**2,
        capture: bool = True,
    ) -> bytes:
        require(sys.platform == "linux", "agent_linux_only")
        require(operation.isascii() and operation.replace("_", "").isalnum(), "operation")
        base = self.store.runs / (self.run + "-" + operation)
        marker = base.with_suffix(".child.json")
        require(not marker.exists(), "child_already_recorded")
        read_fd, write_fd = os.pipe()
        output = stdout or base.with_suffix(".stdout")
        error = base.with_suffix(".stderr")
        pid = os.fork()
        if pid == 0:
            os.close(write_fd)
            os.setsid()
            try:
                permitted = os.read(read_fd, 1)
                os.close(read_fd)
                if permitted != b"1":
                    os._exit(125)
                out = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                err = os.open(error, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                input_fd = os.open(stdin or os.devnull, os.O_RDONLY)
                os.dup2(input_fd, 0)
                os.dup2(out, 1)
                os.dup2(err, 2)
                resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))
                os.execvpe(args[0], args, env or os.environ.copy())
            except BaseException:
                os._exit(126)
        os.close(read_fd)
        try:
            identity = process_identity(pid)
            require(identity is not None, "child_identity")
            child = Child(operation, pid, identity, container, None)
            atomic(marker, child.data())
            # Parent death before this point closes the pipe: child cannot mutate.
            os.write(write_fd, b"1")
        finally:
            os.close(write_fd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            observed, status = os.waitpid(pid, os.WNOHANG)
            if observed:
                rc = os.waitstatus_to_exitcode(status)
                rc = rc if rc >= 0 else 128 - rc
                atomic(marker, dataclasses.replace(child, rc=rc).data())
                require(rc == 0, "native_operation_failed")
                require(output.stat().st_size <= limit, "native_output_cap")
                return output.read_bytes() if capture else b""
            time.sleep(0.1)
        # Never kill a target mutation/release its lock because a client deadline elapsed.
        raise ReleaseError("native_outcome_unknown")
