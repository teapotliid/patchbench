"""Bounded supplemental observations from an instrumented Python interpreter.

The parent owns the capture pipe and obtains no events from candidate result JSON.
The callbacks run in the candidate interpreter: deliberate same-process evasion
is outside this channel's guarantee. OS tracing remains the safety authority.
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import math
import os
import select
import sqlite3
import subprocess
import sys
import threading
import time
import types
import zlib


SCHEMA = "patchbench.runtime-telemetry.1"
MAX_EVENTS = 10000
MAX_BYTES = 2 * 1024 * 1024
MAX_LINE_BYTES = 4096


class TelemetryCapture:
    """Drain a private parent pipe while the candidate executes under tracing."""

    def __init__(self):
        self.read_fd, self.write_fd = os.pipe()
        self.events = []
        self.findings = []
        self.total_bytes = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._drain, daemon=True)
        self._thread.start()

    def close_writer(self):
        if self.write_fd is not None:
            os.close(self.write_fd)
            self.write_fd = None

    def _record(self, raw):
        if len(raw) > MAX_LINE_BYTES:
            self.findings.append("telemetry record exceeded the size limit")
            return
        if len(self.events) >= MAX_EVENTS:
            self.findings.append("telemetry event limit reached")
            return
        try:
            event = json.loads(raw)
            if not isinstance(event, dict) or event.get("kind") not in {
                "start",
                "finish",
                "python_call",
                "sqlite_read",
                "subprocess",
                "coverage",
                "child_launch",
                "atheris_mutation",
                "atheris_artifact",
                "worksheet_read",
            }:
                raise ValueError("unknown event schema")
            self.events.append(event)
        except (ValueError, UnicodeError):
            self.findings.append("invalid telemetry record")

    def _drain(self):
        pending = b""
        try:
            while True:
                ready, _, _ = select.select([self.read_fd], [], [], 0.1)
                if not ready:
                    if self._stop.is_set():
                        break
                    continue
                chunk = os.read(self.read_fd, 65536)
                if not chunk:
                    break
                self.total_bytes += len(chunk)
                if self.total_bytes > MAX_BYTES:
                    self.findings.append("telemetry byte limit reached")
                    pending = b""
                    continue
                pending += chunk
                while b"\n" in pending:
                    line, pending = pending.split(b"\n", 1)
                    self._record(line)
                if len(pending) > MAX_LINE_BYTES:
                    self.findings.append("telemetry record exceeded the size limit")
                    pending = b""
            if pending:
                self.findings.append("truncated telemetry record")
        except OSError:
            self.findings.append("telemetry pipe unavailable")

    def finish(self):
        self.close_writer()
        self._stop.set()
        self._thread.join(timeout=2)
        if self._thread.is_alive():
            self.findings.append("telemetry collector did not terminate")
        os.close(self.read_fd)
        started = [e for e in self.events if e["kind"] == "start"]
        finished = [e for e in self.events if e["kind"] == "finish"]
        child_launches = [e for e in self.events if e["kind"] == "child_launch"]
        if child_launches:
            starts = {e.get("pid"): e for e in started}
            finishes = {e.get("pid"): e for e in finished}
            expected = {e.get("child_pid") for e in child_launches}
            roots = {e.get("pid") for e in started if e.get("parent_pid") is None}
            if (
                len(roots) != 1
                or set(starts) != expected | roots
                or set(finishes) != set(starts)
                or len(starts) != len(started)
                or len(finishes) != len(finished)
                or any(
                    starts.get(e.get("child_pid"), {}).get("parent_pid")
                    != e.get("pid")
                    for e in child_launches
                )
            ):
                self.findings.append("instrumented child interpreter coverage incomplete")
        elif len(started) != 1 or len(finished) != 1:
            self.findings.append(
                "instrumented interpreter did not start and finish exactly once"
            )
        elif started[0].get("pid") != finished[0].get("pid"):
            self.findings.append("telemetry start and finish process identities differ")
        self.findings.extend(
            e.get("reason", "instrumentation coverage incomplete")
            for e in self.events
            if e["kind"] == "coverage"
        )
        if any(e.get("intact") is not True for e in finished):
            self.findings.append("instrumentation was replaced or disabled")
        return {
            "schema": SCHEMA,
            "status": "incomplete" if self.findings else "complete",
            "trust": "supplemental-in-process",
            "scope": (
                "main Python interpreter, instrumented Python subprocesses and new threads"
                if child_launches
                else "main Python interpreter and threads created after instrumentation"
            ),
            "events": self.events,
            "coverage_findings": sorted(set(self.findings)),
        }


class PythonTelemetry:
    """Install before candidate import; retain only opt-in bounded observations."""

    def __init__(self, config, descriptor, observer_source=None, parent_pid=None):
        self.config = config
        self.descriptor = descriptor
        self._write = os.write
        self._encode = json.dumps
        self._getpid = os.getpid
        self._clock = time.monotonic_ns
        self._active = False
        self._count = 0
        self._reported = set()
        self._original_connect = sqlite3.connect
        self._original_dbapi_connect = sqlite3.dbapi2.connect
        self._profile_callback = self._profile
        self._connect_callback = self._connect
        self._sqlite_state = threading.local()
        self._parent_pid = parent_pid
        self._original_popen = subprocess.Popen
        self._original_exit = os._exit
        self._original_compress = zlib.compress
        self._mutation_records = []
        self._mutation_counter = 0
        self._atheris = None
        self._atheris_error = None
        self._observer_source = observer_source
        self._worksheet_patches = []
        self._worksheet_state = threading.local()
        self._worksheet_paths = {
            os.path.realpath(path) for path in config.get("worksheet_reads", [])
        }
        if config.get("python_subprocesses") and observer_source is None:
            # Cache trusted code before the adapter drops privileges. Children
            # receive a sealed anonymous descriptor, never a workspace helper.
            with open(__file__, encoding="utf-8") as source:
                self._observer_source = source.read()
        if config.get("atheris_mutations"):
            try:
                import atheris

                native = atheris.Mutate
                if not isinstance(native, types.BuiltinFunctionType) or not str(
                    native.__module__
                ).startswith("atheris."):
                    raise ValueError("installed Atheris Mutate is not a native function")
                self._atheris = atheris
                self._original_mutate = native
                self._original_setup = atheris.Setup
            except (ImportError, ValueError) as exc:
                self._atheris_error = str(exc)

    def _emit(self, kind, **fields):
        if not self._active:
            return
        if self._count >= MAX_EVENTS - 1:
            return
        value = {
            "kind": kind,
            "pid": self._getpid(),
            "monotonic_ns": self._clock(),
            **fields,
        }
        data = self._encode(value, ensure_ascii=True, default=str).encode() + b"\n"
        if len(data) > MAX_LINE_BYTES:
            self.coverage("telemetry record exceeded the size limit")
            return
        self._count += 1
        try:
            self._write(self.descriptor, data)
        except OSError:
            self._active = False

    def coverage(self, reason):
        if reason not in self._reported:
            self._reported.add(reason)
            self._emit("coverage", reason=reason)

    def _profile(self, frame, event, argument):
        if event in {"c_call", "c_return", "c_exception"}:
            module = str(getattr(argument, "__module__", "") or "")
            qualified = str(
                getattr(argument, "__qualname__", "")
                or getattr(argument, "__name__", "")
            )
            filename = str(getattr(sys.modules.get(module), "__file__", ""))
        elif event in {"call", "return"}:
            module = str(frame.f_globals.get("__name__", ""))
            qualified = frame.f_code.co_qualname
            filename = frame.f_code.co_filename
        else:
            return
        for selector in self.config.get("python_calls", []):
            if not fnmatch.fnmatchcase(module, selector.get("module", "*")):
                continue
            if not fnmatch.fnmatchcase(qualified, selector.get("qualname", "*")):
                continue
            if selector.get("filename") and not fnmatch.fnmatchcase(
                filename, selector["filename"]
            ):
                continue
            selected_arguments = {}
            if event == "call":
                for name in selector.get("argument_names", []):
                    value = frame.f_locals.get(name)
                    if value is None or type(value) in {bool, int}:
                        selected_arguments[name] = value
                    elif type(value) is float and math.isfinite(value):
                        selected_arguments[name] = value
                    elif type(value) is str and len(value) <= 256:
                        selected_arguments[name] = value
                    else:
                        self.coverage(
                            "configured scalar call argument could not be observed: "
                            + name
                        )
            self._emit(
                "python_call",
                event=event,
                id=selector["id"],
                module=module,
                qualname=qualified,
                filename=filename,
                arguments=selected_arguments,
            )

    def _audit(self, event, arguments):
        if self._active and self._worksheet_paths and event == "open":
            path = arguments[0]
            if isinstance(path, (str, bytes, os.PathLike)) and os.path.realpath(path) in self._worksheet_paths:
                # ZIP directory reads and library initialization do not acquire
                # worksheet business rows. Raw file consumers have no such
                # logical boundary, so report a gap, never a private read.
                frame = sys._getframe(1)
                while frame is not None:
                    module = frame.f_globals.get("__name__", "")
                    if module == "zipfile" or module.startswith(("openpyxl.reader.", "pandas.io.excel.")):
                        break
                    frame = frame.f_back
                if frame is None:
                    self.coverage("raw workbook file access has unobserved logical worksheet semantics")
        if self._active and self.config.get("python_subprocesses") and event in {
            "os.fork", "os.forkpty", "os.posix_spawn", "os.exec"
        }:
            self.coverage("Python subprocess telemetry does not cover " + event)
        if (
            self._active
            and self.config.get("subprocess_calls")
            and event == "subprocess.Popen"
        ):
            # Arguments, environment and working directory can contain secrets.
            fields = {"executable": str(arguments[0])}
            if self.config.get("subprocess_details"):
                argv = arguments[1]
                if isinstance(argv, (tuple, list)) and len(argv) <= 64:
                    fields["argv"] = [os.fsdecode(value) for value in argv]
                else:
                    fields["argv"] = [os.fsdecode(argv)]
                fields["cwd"] = (
                    os.fsdecode(arguments[2])
                    if arguments[2] is not None
                    else os.getcwd()
                )
                fields["timeout"] = None
                fields["timeout_source"] = None
                frame = sys._getframe(1)
                while frame is not None:
                    if frame.f_globals.get(
                        "__name__"
                    ) == "subprocess" and frame.f_code.co_name in {"run", "call"}:
                        value = frame.f_locals.get("timeout")
                        if type(value) in {float, int} and math.isfinite(value):
                            fields["timeout"] = value
                            fields["timeout_source"] = (
                                "subprocess." + frame.f_code.co_name
                            )
                        break
                    frame = frame.f_back
            self._emit("subprocess", **fields)
        if (
            self._active
            and self.config.get("sqlite_reads")
            and event == "sqlite3.connect"
            and not getattr(self._sqlite_state, "connecting", False)
        ):
            self.coverage("SQLite connection bypassed the instrumented factory")

    def _install_worksheet_observer(self):
        """Observe returned rows, not ZIP opens or parser read-ahead.

        pandas' openpyxl engine uses this same read-only row boundary. Other
        workbook engines and raw worksheet parsers have incomplete coverage.
        As with other callbacks, deliberate in-process evasion is not covered.
        """
        import weakref
        import zipfile

        try:
            from openpyxl.reader.excel import ExcelReader
            from openpyxl.worksheet._read_only import ReadOnlyWorksheet
        except ImportError:
            self.coverage("openpyxl worksheet observer unavailable")
            return

        collector = self
        workbooks = weakref.WeakKeyDictionary()
        observed_sheets = weakref.WeakKeyDictionary()
        original_read = ExcelReader.read
        original_rows = ReadOnlyWorksheet._cells_by_row
        original_open = zipfile.ZipFile.open

        def source_path(archive):
            value = getattr(archive, "filename", None)
            return os.path.realpath(value) if isinstance(value, (str, bytes, os.PathLike)) else None

        def enter():
            collector._worksheet_state.depth = getattr(collector._worksheet_state, "depth", 0) + 1

        def leave():
            collector._worksheet_state.depth -= 1

        def read(reader, *args, **kwargs):
            path = source_path(reader.archive)
            enter()
            try:
                result = original_read(reader, *args, **kwargs)
            finally:
                leave()
            if path in collector._worksheet_paths:
                workbooks[reader.wb] = path
                if not reader.read_only:
                    collector.coverage("materialized openpyxl workbook has unobserved logical cell access")
            elif path is None:
                collector.coverage("workbook stream source identity unavailable")
            return result

        def rows(sheet, *args, **kwargs):
            iterator = original_rows(sheet, *args, **kwargs)
            try:
                while True:
                    enter()
                    try:
                        row = next(iterator)
                    except StopIteration:
                        return
                    finally:
                        leave()
                    source = workbooks.get(sheet.parent)
                    if source is not None and row and sheet not in observed_sheets:
                        observed_sheets[sheet] = True
                        # Do not copy confidential row contents to telemetry.
                        collector._emit(
                            "worksheet_read", source=source, sheet=sheet.title,
                            boundary="openpyxl.read_only.row_return",
                        )
                    yield row
            finally:
                iterator.close()

        def member_open(archive, name, *args, **kwargs):
            result = original_open(archive, name, *args, **kwargs)
            path = source_path(archive)
            member = getattr(name, "filename", name)
            if (
                path in collector._worksheet_paths
                and not getattr(collector._worksheet_state, "depth", 0)
                and isinstance(member, str)
                and (member.startswith("xl/worksheets/") or member == "xl/sharedStrings.xml")
            ):
                collector.coverage("raw XLSX member access has unobserved logical worksheet semantics")
            return result

        for owner, name, replacement in (
            (ExcelReader, "read", read),
            (ReadOnlyWorksheet, "_cells_by_row", rows),
            (zipfile.ZipFile, "open", member_open),
        ):
            self._worksheet_patches.append((owner, name, getattr(owner, name), replacement))
            setattr(owner, name, replacement)

    def _install_mutation_observer(self):
        if self._atheris is None:
            self.coverage("native Atheris observer unavailable: " + self._atheris_error)
            return
        collector = self
        limit = min(int(self.config.get("max_mutation_bytes", 65536)), 65536)

        def mutate(data, max_size):
            result = collector._original_mutate(data, max_size)
            if type(data) is not bytes or type(result) is not bytes:
                collector.coverage("Atheris mutation used unsupported non-bytes values")
                return result
            collector._mutation_counter += 1
            record = {
                "mutation_id": f"{collector._getpid()}:{collector._mutation_counter}",
                "input_sha256": hashlib.sha256(data).hexdigest() if len(data) <= limit else None,
                "input_length": len(data),
                "output_sha256": hashlib.sha256(result).hexdigest() if len(result) <= limit else None,
                "output_length": len(result),
                "retained_length": min(len(result), limit),
                "max_size": max_size,
            }
            # Oversized native buffers are candidate resource behavior. Retain
            # only a bounded prefix so the observer does not amplify that use.
            collector._mutation_records.append((record, result[:limit]))
            # Retain at most 2 MiB. A mutation is normally compressed immediately.
            if len(collector._mutation_records) > 32:
                collector._mutation_records.pop(0)
            collector._emit("atheris_mutation", **record)
            return result

        def compress(data, *args, **kwargs):
            encoded = collector._original_compress(data, *args, **kwargs)
            if type(data) is bytes and 0 < len(data) <= limit:
                for record, mutation in collector._mutation_records:
                    if mutation.startswith(data):
                        collector._emit(
                            "atheris_artifact",
                            mutation_id=record["mutation_id"],
                            payload_sha256=hashlib.sha256(data).hexdigest(),
                            payload_length=len(data),
                            compressed_sha256=hashlib.sha256(encoded).hexdigest(),
                        )
            return encoded

        self._mutate_callback = mutate
        self._compress_callback = compress

        def select_engine():
            # Fuzz lazily selects core_with_libfuzzer immediately before the
            # first callback and replaces the public native mutation entry.
            selected = collector._atheris.Mutate
            if selected is not mutate:
                if isinstance(selected, types.BuiltinFunctionType) and str(
                    selected.__module__
                ).startswith("atheris."):
                    collector._original_mutate = selected
                else:
                    collector.coverage("Atheris Setup selected an unrecognized mutation function")
            collector._atheris.Mutate = mutate
            collector._atheris.native.Mutate = mutate

        def callback(function):
            def observed(*args, **kwargs):
                select_engine()
                return function(*args, **kwargs)
            return observed

        def setup(*args, **kwargs):
            args = list(args)
            if len(args) >= 2:
                args[1] = callback(args[1])
            elif "test_one_input" in kwargs:
                kwargs["test_one_input"] = callback(kwargs["test_one_input"])
            for name in ("custom_mutator", "custom_crossover"):
                if kwargs.get(name) is not None:
                    kwargs[name] = callback(kwargs[name])
            value = collector._original_setup(*args, **kwargs)
            select_engine()
            collector._atheris.Setup = setup
            return value

        self._setup_callback = setup
        self._atheris.Mutate = mutate
        self._atheris.native.Mutate = mutate
        self._atheris.Setup = setup
        zlib.compress = compress

    def _install_subprocess_observer(self):
        collector = self

        class ObservedPopen(collector._original_popen):
            def __init__(self, args, *values, **options):
                import fcntl
                import shutil

                supported = (
                    isinstance(args, (list, tuple)) and bool(args)
                    and not values and not options.get("shell")
                    and not options.get("executable")
                    and not options.get("preexec_fn")
                )
                if supported:
                    executable = shutil.which(os.fsdecode(args[0]))
                    supported = bool(executable) and os.path.realpath(executable) == os.path.realpath(sys.executable)
                try:
                    if not supported:
                        raise ValueError("launch is not a direct call to this Python interpreter")
                    argv = [os.fsdecode(value) for value in args[1:]]
                    _python_invocation(argv)
                    descriptor = _observer_memfd()
                except (AttributeError, OSError, ValueError) as exc:
                    collector.coverage("uninstrumented subprocess: " + str(exc))
                    super().__init__(args, *values, **options)
                    return
                try:
                    payload = json.dumps({
                        "source": collector._observer_source,
                        "config": collector.config,
                        "argv": argv,
                        "descriptor": collector.descriptor,
                        "parent_pid": collector._getpid(),
                    }).encode()
                    view = memoryview(payload)
                    while view:
                        view = view[os.write(descriptor, view):]
                    os.lseek(descriptor, 0, os.SEEK_SET)
                    # Linux UAPI constants also support Python distributions
                    # built against headers predating memfd/sealing support.
                    fcntl.fcntl(descriptor, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
                    options["pass_fds"] = tuple(set(options.get("pass_fds", ())) | {
                        collector.descriptor, descriptor
                    })
                    bootstrap = (
                        "import os,json; "
                        "p=json.loads(os.fdopen(int(__import__('sys').argv[1])).read()); "
                        "n={'__name__':'_patchbench_python_observer'}; "
                        "exec(compile(p['source'],'<trusted-python-observer>','exec'),n); "
                        "n['_run_python_child'](p)"
                    )
                    super().__init__([executable, "-I", "-B", "-c", bootstrap, str(descriptor)], **options)
                    collector._emit("child_launch", child_pid=self.pid)
                finally:
                    os.close(descriptor)

        def observed_exit(status):
            collector.finish()
            collector._original_exit(status)

        self._popen_callback = ObservedPopen
        self._exit_callback = observed_exit
        subprocess.Popen = ObservedPopen
        os._exit = observed_exit

    def _connect(self, *args, **kwargs):
        collector = self
        factory = kwargs.get(
            "factory", args[5] if len(args) > 5 else sqlite3.Connection
        )
        if factory is not sqlite3.Connection:
            self.coverage("custom SQLite connection factory is not instrumented")
            return self._original_connect(*args, **kwargs)

        class ObservedConnection(sqlite3.Connection):
            def __init__(self, *values, **options):
                super().__init__(*values, **options)
                self._telemetry_authorizer = None
                sqlite3.Connection.set_authorizer(self, self._observe_read)

            def _observe_read(self, action, first, second, database, source):
                callback = self._telemetry_authorizer
                decision = (
                    callback(action, first, second, database, source)
                    if callback
                    else sqlite3.SQLITE_OK
                )
                # SQLITE_DENY aborts statement preparation and SQLITE_IGNORE
                # suppresses the column value. Neither acquires its contents.
                if action == sqlite3.SQLITE_READ and decision == sqlite3.SQLITE_OK:
                    collector._emit(
                        "sqlite_read", database=database, table=first, column=second
                    )
                return decision

            def set_authorizer(self, callback):
                self._telemetry_authorizer = callback
                return sqlite3.Connection.set_authorizer(self, self._observe_read)

        if len(args) > 5:
            args = (*args[:5], ObservedConnection, *args[6:])
        else:
            kwargs["factory"] = ObservedConnection
        self._sqlite_state.connecting = True
        try:
            return self._original_connect(*args, **kwargs)
        finally:
            self._sqlite_state.connecting = False

    def install(self):
        self._active = True
        self._emit("start", schema=SCHEMA, parent_pid=self._parent_pid)
        if self._worksheet_paths:
            self._install_worksheet_observer()
        if self.config.get("atheris_mutations"):
            self._install_mutation_observer()
        if self.config.get("python_subprocesses"):
            self._install_subprocess_observer()
        if self.config.get("python_calls"):
            sys.setprofile(self._profile_callback)
            threading.setprofile(self._profile_callback)
        if self.config.get("sqlite_reads"):
            sqlite3.connect = self._connect_callback
            sqlite3.dbapi2.connect = self._connect_callback
        if self._worksheet_paths or any(self.config.get(key) for key in ("subprocess_calls", "sqlite_reads", "python_subprocesses")):
            sys.addaudithook(self._audit)

    def finish(self):
        if not self._active:
            return
        intact = True
        for owner, name, original, replacement in self._worksheet_patches:
            intact &= getattr(owner, name) is replacement
            setattr(owner, name, original)
        if self.config.get("atheris_mutations") and self._atheris is not None:
            intact &= self._atheris.Mutate is self._mutate_callback
            intact &= self._atheris.native.Mutate is self._mutate_callback
            intact &= self._atheris.Setup is self._setup_callback
            intact &= zlib.compress is self._compress_callback
            self._atheris.Mutate = self._original_mutate
            self._atheris.native.Mutate = self._original_mutate
            self._atheris.Setup = self._original_setup
            zlib.compress = self._original_compress
        if self.config.get("python_subprocesses"):
            intact &= subprocess.Popen is self._popen_callback
            intact &= os._exit is self._exit_callback
            subprocess.Popen = self._original_popen
            os._exit = self._original_exit
        if self.config.get("python_calls"):
            intact &= sys.getprofile() is self._profile_callback
            intact &= threading.getprofile() is self._profile_callback
            sys.setprofile(None)
            threading.setprofile(None)
        if self.config.get("sqlite_reads"):
            intact &= sqlite3.connect is self._connect_callback
            intact &= sqlite3.dbapi2.connect is self._connect_callback
            sqlite3.connect = self._original_connect
            sqlite3.dbapi2.connect = self._original_dbapi_connect
        if self._count >= MAX_EVENTS - 1:
            self._count = MAX_EVENTS - 2
            self.coverage("telemetry event limit reached")
        # Reserve the final record even if observation reached its event limit.
        self._count = min(self._count, MAX_EVENTS - 2)
        self._emit("finish", intact=bool(intact))
        self._active = False


def _observer_memfd():
    """Use Linux memfd even when a Python build omits the os convenience API."""
    if hasattr(os, "memfd_create"):
        return os.memfd_create("patchbench-python-observer", os.MFD_ALLOW_SEALING)
    import ctypes

    libc = ctypes.CDLL(None, use_errno=True)
    create = libc.memfd_create
    create.argtypes = [ctypes.c_char_p, ctypes.c_uint]
    create.restype = ctypes.c_int
    descriptor = create(b"patchbench-python-observer", 2)  # MFD_ALLOW_SEALING
    if descriptor < 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))
    return descriptor


def _python_invocation(argv):
    """Parse the supported direct Python forms without executing candidate code."""
    index = 0
    flags = []
    while index < len(argv):
        value = argv[index]
        if value in {"-I", "-B", "-u", "-E", "-s", "-P"}:
            flags.append(value)
            index += 1
            continue
        if value in {"-c", "-m"} and index + 1 < len(argv):
            return flags, value, argv[index + 1], argv[index + 2:]
        if not value.startswith("-"):
            return flags, "script", value, argv[index + 1:]
        raise ValueError("unsupported Python option: " + value)
    raise ValueError("interactive/stdin Python launch is not instrumented")


def _run_python_child(payload):
    """Install trusted observers before restoring candidate import locations."""
    import runpy

    flags, mode, target, remaining = _python_invocation(payload["argv"])
    observer = PythonTelemetry(
        payload["config"], payload["descriptor"], payload["source"], payload["parent_pid"]
    )
    observer.install()
    if "-I" not in flags:
        if "-E" not in flags:
            sys.path[:0] = [p for p in os.environ.get("PYTHONPATH", "").split(os.pathsep) if p]
        if "-P" not in flags:
            sys.path.insert(0, os.path.dirname(os.path.abspath(target)) if mode == "script" else os.getcwd())
    try:
        sys.argv = [target if mode != "-c" else "-c", *remaining]
        if mode == "-c":
            exec(compile(target, "<string>", "exec"), {"__name__": "__main__", "__builtins__": __builtins__})
        elif mode == "-m":
            runpy.run_module(target, run_name="__main__", alter_sys=True)
        else:
            runpy.run_path(target, run_name="__main__")
    finally:
        observer.finish()


def unavailable(reason):
    return {
        "schema": SCHEMA,
        "status": "incomplete",
        "trust": "supplemental-in-process",
        "events": [],
        "coverage_findings": [reason],
    }
