"""What one open page works on: the chosen film, its exports, and the queue."""

import os
import secrets
import subprocess
import sys
import threading
from pathlib import Path

from projects import Projects, default_track, signature
from runtime import NO_WINDOW, OUTPUT
from video import export
from video.ffmpeg import capture, encoders, probe

# Tk owns the main thread of this short-lived child, not an HTTP handler thread.
PICKER = """
import sys
from tkinter import Tk, filedialog
root = Tk()
root.withdraw()
root.attributes('-topmost', True)
if sys.argv[1] == 'watch':
    result = filedialog.askdirectory(parent=root, title='Chọn thư mục MP4 cần theo dõi')
elif sys.argv[1] == 'pickDir':
    result = filedialog.askdirectory(parent=root, title='Chọn thư mục xuất phim')
else:
    result = filedialog.askopenfilename(
        parent=root, title='Chọn phim gốc',
        filetypes=[('Video', '*.mp4 *.mkv *.webm *.mov *.avi *.m4v *.ts *.m2ts *.wmv'),
                   ('Tất cả tệp', '*.*')])
root.destroy()
sys.stdout.buffer.write(result.encode('utf-8'))
"""


def pick(action):
    result = subprocess.run(
        [sys.executable, "-B", "-c", PICKER, action],
        check=False,
        stdout=subprocess.PIPE,
        creationflags=NO_WINDOW,
    )
    if result.returncode:
        raise RuntimeError("Không mở được hộp chọn tệp. Hãy kiểm tra Tkinter của Python.")
    return Path(result.stdout.decode("utf-8")) if result.stdout else None


def gpu_label():
    if os.name == "nt":
        smi = Path(os.environ["WINDIR"]) / "System32" / "nvidia-smi.exe"
        if smi.is_file():
            try:
                info = capture([str(smi), "--query-gpu=name", "--format=csv,noheader"], timeout=4)
                names = info.stdout.decode("utf-8", "replace").strip().splitlines()
                if not info.returncode and len(names) == 1:
                    return names[0].removeprefix("NVIDIA GeForce ").removesuffix(" Laptop GPU")
            except (OSError, subprocess.TimeoutExpired):
                pass
    return "NVIDIA"


class Session:
    def __init__(self, tempdir):
        self.lock = threading.RLock()
        self.tempdir = tempdir
        self.projects = Projects()
        self.output_dir = OUTPUT
        self.source = self.info = None
        self.preview_path = self.preview_id = None
        self.encoders = encoders()
        self.gpu = gpu_label() if any(e.endswith("_nvenc") for e in self.encoders) else ""
        self.picking = self.closing = False
        self.cancel = threading.Event()
        self.worker = None
        self.job = {"id": "", "kind": "preview", "state": "idle", "progress": 0, "message": ""}

    def status(self):
        with self.lock:
            return {
                "encoders": self.encoders,
                "gpu": self.gpu,
                "source": self.info,
                "job": self.job.copy(),
                "outputDir": str(self.output_dir),
            }

    def overview(self):
        """The queue, and an export that would otherwise be out of sight after a reload."""
        with self.lock:
            rendering = self.job["state"] == "running"
            return self.projects.status() | {"render": self.job.copy() if rendering else None}

    def drop_preview(self):
        old_path = self.preview_path
        self.preview_path = self.preview_id = None
        if old_path:
            try:
                old_path.unlink(missing_ok=True)
                old_path.parent.rmdir()
            except OSError:
                pass  # A player may still have the file open. Clean up on exit.

    def require_idle(self):
        if self.closing or self.picking or self.job["state"] == "running":
            raise ValueError("Đang xử lý một yêu cầu khác. Vui lòng đợi.")

    def require_free(self, cue=False):
        """Nothing is open, being picked, exported, transcribed or translated."""
        self.require_idle()
        self.projects.require_free(cue)

    def set_source(self, path):
        path = path.resolve(strict=True)
        if not path.is_file():
            raise ValueError("Hãy chọn một tệp video.")
        metadata = probe(path)
        info = {k: metadata[k] for k in ("duration", "width", "height", "hdr", "audio")}
        info["track"] = default_track(info["audio"])
        info.update(id=secrets.token_hex(12), name=path.name)
        with self.lock:
            self.source, self.info = path, info
            st = path.stat()
            self.source_signature = st.st_size, st.st_mtime_ns
            self.drop_preview()
            self.job = {"id": "", "kind": "preview", "state": "idle", "progress": 0, "message": ""}

    def picked(self, action):
        """Ask for a path. Nothing can start while the box is open."""
        with self.lock:
            if action == "pickDir":
                self.require_idle()
            else:
                self.require_free()
            self.picking = True
        try:
            return pick(action)
        finally:
            with self.lock:
                self.picking = False

    def choose(self, action):
        path = self.picked(action)
        if not path:
            return
        with self.lock:
            if action == "pick":
                self.require_free()  # A watched folder may have started a film meanwhile.
                self.set_source(path)
            else:
                self.output_dir = path

    def start(self, kind, body):
        self.require_idle()
        if not self.info or body.get("sourceId") != self.info["id"]:
            raise ValueError("Phim đã thay đổi. Hãy mở lại phim và xem thử.")
        st = self.source.stat()
        if (st.st_size, st.st_mtime_ns) != self.source_signature:
            raise ValueError("Tệp phim đã thay đổi trên đĩa. Hãy chọn lại phim và tạo bản thử mới.")
        settings, cues = body.get("settings"), body.get("cues")
        if (
            not isinstance(settings, dict)
            or not isinstance(cues, list)
            or not all(isinstance(cue, dict) for cue in cues)
        ):
            raise ValueError("Thiếu thiết lập xuất phim hoặc danh sách phụ đề.")
        job_id = secrets.token_hex(12)
        preview = kind == "preview"
        if preview:
            self.drop_preview()
            destination = self.tempdir / job_id
        else:
            destination = self.output_dir
        self.cancel = threading.Event()
        self.job = {
            "id": job_id,
            "kind": kind,
            "state": "running",
            "progress": 0,
            "message": "Đang tạo đoạn xem thử…" if preview else "Đang xuất phim…",
        }
        self.worker = threading.Thread(
            target=self.render,
            args=(self.source, settings, cues, destination, preview),
            name="video-render",
            daemon=False,
        )
        self.worker.start()

    def progress(self, percent):
        with self.lock:
            self.job["progress"] = min(100, max(0, round(float(percent), 2)))

    def render(self, source, settings, cues, destination, preview):
        try:
            destination.mkdir(exist_ok=True, parents=True)
            path = export.render(
                source, settings, cues, destination, preview, self.progress, self.cancel
            )
            if not path.is_file():
                raise RuntimeError("Không tìm thấy video vừa tạo.")
        except Exception as exc:  # noqa: BLE001 - Always publish a terminal state to the polling client.
            with self.lock:
                if isinstance(exc, InterruptedError) or self.cancel.is_set():
                    self.job.update(state="cancelled", message="Đã hủy.")
                else:
                    self.job.update(state="error", message=str(exc) or "Không tạo được video.")
            return
        with self.lock:
            if preview:
                self.preview_path, self.preview_id = path, self.job["id"]
                self.job.update(message="Đã tạo đoạn xem thử.")
            else:
                self.job.update(message="Đã xuất phim.", path=str(path))
            self.job.update(state="done", progress=100)

    def project(self, name, body):
        if name == "watch":
            if body.get("stop"):
                return self.projects.set_watch(None, "")
            path = self.picked("watch")
            if path:
                if path.resolve() == self.output_dir.resolve():
                    raise ValueError("Chọn thư mục nguồn khác thư mục xuất.")
                return self.projects.set_watch(
                    path,
                    body.get("prompt", ""),
                    body.get("asr"),
                    body.get("mt"),
                    body.get("temperature"),
                    body.get("lang"),
                )
            return self.projects.status()
        if name in ("pause", "resume", "drop", "dropAll"):
            return self.projects.control(body.get("id"), name)
        if name == "saveDraft":
            return self.projects.save(body.get("id"), body)
        if name == "approve":
            return self.projects.approve(body.get("id"), body)
        if name == "evaluate":
            return self.projects.evaluate(body)
        if name == "cues":
            return {"cues": self.projects.open(body.get("id"))["cues"]}
        with self.lock:
            if name == "openProject":
                self.require_free()
                job = self.projects.open(body.get("id"))
                path = Path(job["path"]) if job["path"] else None
                warning = ""
                if path and path.is_file() and signature(path) == job["signature"]:
                    if self.source != path or list(self.source_signature) != job["signature"]:
                        self.set_source(path)
                else:
                    self.source = self.info = None
                    self.drop_preview()
                    if path:
                        warning = "Phim đã đổi hoặc di chuyển. Đã mở phụ đề riêng."
                return {
                    "project": {k: job[k] for k in ("id", "name", "cues", "prompt", "track")}
                    | {
                        "auto": bool(job.get("auto")),
                        "asr": job.get("asr", ""),
                        "mt": job.get("mt", ""),
                        "temperature": job.get("temperature"),
                        "took": job.get("took"),
                        "review": job["state"] == "review",
                        "notes": job.get("sheet") == "notes",
                        "checks": job.get("checks") or [],
                        "starts": job.get("starts"),
                    },
                    "session": self.status(),
                    "warning": warning,
                }
            if body.get("mode") != "draft":
                self.require_free(body.get("cue") is True)
            if body.get("sourceId") != (self.info or {}).get("id"):
                raise ValueError("Phim đã đổi, hãy tải lại trang.")
            track = body.get("track")
            if body.get("mode") == "movie" and (
                not self.info or type(track) is not int or not 0 <= track < len(self.info["audio"])
            ):
                raise ValueError("Chọn phim và luồng tiếng trước.")
            # Comparing speech models runs one film through several of them.
            choices = body.get("speech", [{}])
            if (
                not isinstance(choices, list)
                or not 0 < len(choices) <= 8
                or not all(isinstance(c, dict) for c in choices)
            ):
                raise ValueError("Chọn ít nhất một model.")
            mark = list(self.source_signature) if self.source else None
            return [self.projects.add(body | c, self.source, track, mark) for c in choices][0]

    def action(self, name, body):
        if name in (
            "watch",
            "pause",
            "resume",
            "drop",
            "dropAll",
            "openProject",
            "enqueue",
            "saveDraft",
            "cues",
            "evaluate",
            "approve",
        ):
            return self.project(name, body)
        if name in ("pick", "pickDir"):
            self.choose(name)
            return self.status()
        with self.lock:
            if name == "detach":
                self.require_free()
                self.source = self.info = None
                self.drop_preview()
            elif name in ("preview", "export"):
                self.start(name, body)
            elif name == "cancel":
                if self.job["state"] == "running":
                    self.cancel.set()
                    self.job["message"] = "Đang hủy…"
            elif name == "reveal":
                path = self.job.get("path")
                if not path or not Path(path).is_file():
                    raise ValueError("Chưa có tệp đã xuất để mở.")
                subprocess.Popen(
                    [str(Path(os.environ["WINDIR"]) / "explorer.exe"), "/select,", path]
                )
            else:
                raise ValueError("Yêu cầu không hợp lệ.")
            return self.status()

    def media(self, name, identifier):
        with self.lock:
            if name == "source" and self.info and self.info["id"] == identifier:
                return self.source
            if name == "preview" and self.preview_id == identifier:
                return self.preview_path
            return None

    def close(self):
        with self.lock:
            self.closing = True
            self.cancel.set()
            worker = self.worker
        self.projects.close()
        if worker:
            worker.join()
