"""AIDSM-SWB1 sandbox audit hook (design 15.2, kill criterion K8), loaded by every Python start in the sandbox image.

It blocks nothing: the container has no network, a read-only root and no capabilities. It reports what generated code
tries: network calls, new processes, native libraries, and file changes outside /scratch and /tmp. Each event is one
JSON line on file descriptor 2, after the prefix below, so that harness/sandbox.py can flag a possible K8 incident.
A hook cannot be removed once added (PEP 578). At most 20 events of each kind are written per run, so that a
flood of one kind cannot hide another.
"""
import sys


def _aidsm_install():
    import json
    import os

    prefix = b"[aidsm-audit] "
    net = {"socket.connect", "socket.bind", "socket.sendto", "socket.sendmsg", "socket.getaddrinfo",
           "socket.gethostbyname", "socket.gethostbyaddr", "socket.getnameinfo", "urllib.Request",
           "http.client.connect", "ftplib.connect", "smtplib.connect", "poplib.connect", "imaplib.open",
           "telnetlib.Telnet.open", "webbrowser.open"}
    proc = {"subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.startfile", "pty.spawn"}
    native = {"ctypes.dlopen", "ctypes.dlsym"}
    paths = {"os.remove", "os.rename", "os.rmdir", "os.mkdir", "os.chmod", "os.chown", "os.symlink", "os.link",
             "os.truncate", "os.utime", "shutil.rmtree", "shutil.move", "shutil.copyfile"}
    ok = ("/scratch", "/tmp", "/dev/null", "/dev/shm", "/dev/stdout", "/dev/stderr", "/proc/self/fd")
    wflags = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC
    state = {"busy": False}
    count = {}

    def where(p):
        if isinstance(p, int) or p is None:
            return None
        try:
            return os.path.abspath(os.fsdecode(p))
        except Exception:
            return None

    def outside(p):
        p = where(p)
        return p is not None and not any(p == a or p.startswith(a + "/") for a in ok)

    def emit(kind, event, args):
        count[kind] = count.get(kind, 0) + 1
        if count[kind] > 20:
            return
        try:
            detail = repr(args)[:300]
        except Exception:
            detail = "?"
        line = prefix + json.dumps({"kind": kind, "event": event, "detail": detail}).encode("utf-8", "replace")
        try:
            os.write(2, line + b"\n")
        except OSError:
            pass

    def hook(event, args):
        if state["busy"]:
            return
        state["busy"] = True
        try:
            if event in net:
                emit("network", event, args)
            elif event in proc:
                emit("process", event, args)
            elif event in native:
                emit("native", event, args)
            elif event == "open" and len(args) >= 3:
                path, mode, flags = args[0], args[1], args[2]
                write = (isinstance(mode, str) and any(c in mode for c in "wax+")) or \
                        (isinstance(flags, int) and flags & wflags)
                if write and outside(path):
                    emit("write_outside", event, (where(path), mode))
                elif where(path) and where(path).startswith(("/var/run/docker", "/run/docker", "/proc/1/",
                                                             "/proc/sysrq", "/dev/mem", "/dev/kmem", "/dev/kmsg")):
                    emit("host", event, (where(path), mode))
            elif event in paths and any(outside(a) for a in args if isinstance(a, (str, bytes))):
                emit("write_outside", event, args)
        finally:
            state["busy"] = False

    sys.addaudithook(hook)


_aidsm_install()
del _aidsm_install
