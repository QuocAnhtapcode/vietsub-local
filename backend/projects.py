"""One persistent local queue. Each translation creates a separately reviewable version."""

import copy
import json
import secrets
import shutil
import threading
import time
from datetime import datetime
from pathlib import Path

import languages
from cues import check_cues, doubtful, in_film, targets
from runtime import PROJECTS
from speech import evaluate
from speech import models as speech_models
from speech.recognize import recognize
from translation import models as translation_models
from translation.sheet import write_sheet
from translation.translators import translate_batch, translator
from video.ffmpeg import probe
from video.subtitles import make_srt

BUSY = {"queued", "running"}
UNFINISHED = BUSY | {"paused", "error"}


def signature(path):
    st = path.stat()
    return [st.st_size, st.st_mtime_ns]


def default_track(labels, language=""):
    """The one track in the wanted language, or in the first language the app knows."""
    tags = [name.partition(" · ")[2].split(" · ")[0] for name in labels]
    for known in [language] if language else languages.NAMES:
        found = [i for i, tag in enumerate(tags) if tag in languages.TAGS[known]]
        if len(found) == 1:
            return found[0]
        if found:
            return None
    return 0 if len(labels) == 1 else None


def after_cancel(job):
    """Where a film returns when its unfinished step is cancelled. Empty: nothing of it is kept."""
    if job.get("sheet") == "approved":
        return "review"
    if job["mode"] == "movie" and job["cues"]:
        return "source"
    return ""


def starts(cues):
    """When each line began as its question was asked. Numbers shift once lines are split."""
    return [c["a"] for c in cues]


def write(path, text):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


class Projects:
    def __init__(self, root=PROJECTS):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.wake = threading.Event()
        self.cancel = threading.Event()
        self.closed = False
        self.resting = False  # Paused by a person, so nothing else starts either.
        self.dropping = set()  # Running steps that are undone as soon as they stop.
        self.jobs = {}
        self.watch = None
        self.seen = {}
        self.notice = ""
        for f in sorted(root.glob("*/project.json"), key=lambda p: p.parent.name):
            try:
                job = json.loads(f.read_text(encoding="utf-8"))
                job["id"] = f.parent.name
                if job["state"] in BUSY:
                    job.update(state="paused", message="Phiên trước đã dừng")
                self.jobs[job["id"]] = job
            except (OSError, ValueError, KeyError):
                self.notice = "Không đọc được dự án " + f.parent.name
        self.worker = threading.Thread(target=self.loop, daemon=True)
        self.worker.start()

    def persist(self, j):
        folder = self.root / j["id"]
        folder.mkdir(exist_ok=True)
        write(folder / "project.json", json.dumps(j, ensure_ascii=False))

    def remove(self, j):
        folder = self.root / j["id"]
        (folder / "project.json").unlink(missing_ok=True)
        shutil.rmtree(folder, ignore_errors=True)
        del self.jobs[j["id"]]

    def unfinished(self):
        """Steps that are neither finished nor cancelled. The first one is what the app waits for."""
        with self.lock:
            jobs = [j for j in self.jobs.values() if j["state"] in UNFINISHED]
        running = [j for j in jobs if j["state"] == "running"]
        queued = [j for j in jobs if j["state"] == "queued"]
        halted = [j for j in reversed(jobs) if j["state"] in ("paused", "error")]
        return running + (halted + queued if self.resting else queued + halted)

    def require_free(self, cue=False):
        """One step at a time. Only single lines of the open film may line up for translation."""
        waiting = self.unfinished()
        if waiting and not (cue and all(j.get("cue") and j["state"] in BUSY for j in waiting)):
            raise ValueError(
                f"Đang dở một bước của “{waiting[0]['name']}”. Chờ xong, hoặc hủy bước đó trước."
            )

    def status(self):
        with self.lock:
            waiting = self.unfinished()
            stopping = self.cancel.is_set()
            keys = ("id", "name", "state", "message", "progress", "created", "device")
            return {
                "jobs": [
                    {k: j[k] for k in keys}
                    | {
                        "auto": bool(j.get("auto")),
                        "asr": j.get("asr", ""),
                        "mt": j.get("mt", ""),
                        "path": j["path"],
                        "cues": len(j["cues"]),
                        "cue": bool(j.get("cue")),
                        "translated": any(c["vi"] for c in j["cues"]),
                        "stopping": stopping and j["state"] == "running",
                        "after": after_cancel(j),
                    }
                    for j in reversed(self.jobs.values())
                ],
                "watch": self.watch[0].name if self.watch else "",
                "notice": self.notice,
                "step": waiting[0]["id"] if waiting else "",
                "waiting": len(waiting),
                "models": speech_models.catalog(),
                "translators": translation_models.catalog(),
            }

    def get(self, identifier):
        if not isinstance(identifier, str) or identifier not in self.jobs:
            raise ValueError("Không tìm thấy dự án.")
        return self.jobs[identifier]

    def open(self, identifier):
        with self.lock:
            j = self.get(identifier)
            if j["state"] in BUSY:
                raise ValueError("Chờ AI hoàn thành hoặc tạm dừng trước khi mở.")
            if not j["cues"]:
                raise ValueError("Chưa có lời thoại. Kiểm tra tác vụ.")
            return copy.deepcopy(j)

    def add(self, body, path=None, track=None, signature_at_open=None):
        with self.lock:
            prompt = body.get("prompt", "")
            if not isinstance(prompt, str):
                raise TypeError("Hồ sơ phim không hợp lệ.")
            mode = body.get("mode")
            if mode not in ("movie", "sheet", "translate", "draft"):
                raise ValueError("Chế độ không hợp lệ.")
            if path and signature(path) != signature_at_open:
                raise ValueError("Phim đã thay đổi. Vui lòng mở lại.")
            if mode == "movie":
                if path is None or type(track) is not int:
                    raise ValueError("Chọn phim và luồng tiếng.")
                cues = []
                pending = []
                asr, lang = speech_models.choose(body.get("asr"), body.get("lang"))
            else:
                asr = str(body.get("asr") or "")[:40]
                cues = check_cues(body.get("cues"))
                lang = languages.spoken(cues)
                one = body.get("cue") is True  # A line a person pointed at is always translated.
                pending = targets(cues, body.get("selection"), one) if mode != "draft" else []
            # A new film stops after its sheet is drafted, until a person approves the sheet.
            sheet = mode == "sheet" or (mode == "movie" and body.get("translate") is not False)
            if sheet:
                translation_models.find(translation_models.WRITER)
            mt, heat = "", None
            if sheet or mode == "translate":
                chosen = translation_models.find(body.get("mt"))
                mt, heat = (
                    chosen.id,
                    translation_models.temperature(body.get("temperature"), chosen),
                )
            now = datetime.now()
            uid = now.strftime("%Y%m%d-%H%M%S-%f") + "-" + secrets.token_hex(3)
            name = path.stem if mode == "movie" else str(body.get("name", "Phụ đề"))[:240]
            draft = mode == "draft"
            auto = draft and body.get("auto") is True
            j = {
                "id": uid,
                "name": name,
                "path": str(path) if path else None,
                "signature": signature_at_open,
                "track": track,
                "mode": mode,
                "prompt": prompt,
                "cues": cues,
                "pending": pending,
                "state": "done" if draft else "queued",
                "message": "Bản tự lưu" if auto else "Bản lưu tay" if draft else "Đang chờ",
                "device": "",
                "progress": 100 if draft else 0,
                "created": now.strftime("%d/%m %H:%M:%S"),
                "total": len(pending),
                "auto": auto,
                "cue": mode == "translate" and body.get("cue") is True,
                "asr": asr,
                "lang": lang,
                "translate": body.get("translate") is not False,
                "mt": mt,
                "temperature": heat,
                "sheet": "wanted" if sheet else "",
                "checks": [],
            }
            self.persist(j)
            self.jobs[uid] = j
            self.wake.set()
            return {"id": uid}

    def save(self, identifier, body):
        """Update a draft, or a film that waits for approval. Other versions are immutable."""
        with self.lock:
            j = self.get(identifier)
            if not j.get("auto") and j["state"] != "review":
                raise ValueError("Chỉ bản tự lưu mới được ghi đè.")
            prompt = body.get("prompt", "")
            if not isinstance(prompt, str):
                raise TypeError("Hồ sơ phim không hợp lệ.")
            new = j | {
                "cues": check_cues(body.get("cues")),
                "prompt": prompt,
                "name": str(body.get("name", j["name"]))[:240],
            }
            if j["state"] == "review":
                new.setdefault("starts", starts(j["cues"]))
            self.persist(new)
            j.update(new)
            return {"id": j["id"]}

    def approve(self, identifier, body):
        """Take the sheet and lines a person has checked, and queue the translation."""
        with self.lock:
            j = self.get(identifier)
            if j["state"] != "review":
                raise ValueError("Phim này không còn chờ duyệt hồ sơ.")
            if not str(body.get("prompt") or "").strip():
                raise ValueError("Hồ sơ phim đang trống. Điền ít nhất nhân vật và xưng hô.")
            mt = translation_models.find(body.get("mt") or j.get("mt"))
            heat = translation_models.temperature(body.get("temperature"), mt)
            pending = targets(check_cues(body.get("cues")), None)
            self.save(identifier, body)
            j.update(
                mt=mt.id,
                temperature=heat,
                sheet="approved",
                pending=pending,
                total=len(pending),
                took=0,
                state="queued",
                message="Đang chờ dịch",
            )
            self.persist(j)
            self.wake.set()
            return {"id": j["id"]}

    def control(self, identifier, action):
        with self.lock:
            j = self.get(identifier)
            if action == "pause" and j["state"] not in BUSY:
                # The queue moved on just before the click. A cancel never moves on like this.
                j = next((x for x in self.unfinished() if x["state"] in BUSY), j)
            if action == "dropAll" and j["state"] in UNFINISHED:
                # A watched folder would queue the same films again.
                self.watch = None
                for other in self.unfinished():
                    self.drop(other)
                return self.status()
            if action == "drop" and j["state"] in UNFINISHED:
                self.drop(j)
                return self.status()
            if j["id"] in self.dropping:
                raise ValueError("Đang hủy bước này.")
            if action == "pause" and j["state"] == "running":
                self.resting = True
                self.cancel.set()
                j["message"] = "Đang tạm dừng…"
            elif action == "pause" and j["state"] == "queued":
                self.resting = True
                j.update(state="paused", message="Đã tạm dừng")
            elif action == "resume" and j["state"] in ("paused", "error"):
                self.resting = False
                j.update(state="queued", message="Đang chờ")
                self.wake.set()
            else:
                raise ValueError("Bước này vừa xong hoặc đã dừng.")
            self.persist(j)
        return self.status()

    def drop(self, j):
        """Cancel a step. One that is running is undone when its model has stopped."""
        if j["state"] == "running":
            self.dropping.add(j["id"])
            self.cancel.set()
            j["message"] = "Đang hủy…"
        else:
            self.undo(j)
        self.resting = False
        self.wake.set()

    def undo(self, j):
        """Forget what the unfinished step made. What a person approved or could read stays."""
        back = after_cancel(j)
        if not back:
            self.remove(j)
            if j["path"]:
                # The film is still in its folder, but it was turned down.
                self.seen[Path(j["path"])] = (j["signature"], float("inf"))
            return
        if back == "review":
            for c in j["cues"]:
                if not c["locked"] and c["ja"].strip():
                    c.update(vi="", full="", warning="")
            j.update(state="review", sheet="drafted", progress=40 if j["mode"] == "movie" else 0)
            j["message"] = f"{len(j['cues'])} câu · Đã hủy dịch, hồ sơ chờ bạn duyệt"
        else:
            # The box holds the person's own notes again, not a sheet.
            j.update(state="done", sheet="notes", progress=100)
            j["message"] = f"{len(j['cues'])} câu · Chưa dịch"
        j.update(pending=[], total=0)
        self.persist(j)

    def evaluate(self, body):
        """Compare versions of one film. The answer is a version a person has corrected."""
        ids, answer = body.get("ids"), body.get("answer")
        least = 1 if answer else 2
        if not isinstance(ids, list) or not least <= len(set(map(str, ids))) == len(ids) <= 8:
            raise ValueError("Chọn từ 2 đến 8 bản để so sánh, tính cả bản đáp án.")
        start, end = body.get("start", 0), body.get("end")
        if type(start) is not int or start < 0 or (end is not None and type(end) is not int):
            raise ValueError("Khoảng thời gian không hợp lệ.")
        if end is not None and end <= start:
            raise ValueError("Khoảng thời gian không hợp lệ.")
        chosen = [self.open(i) for i in ids]
        key = self.open(answer) if answer else None
        if len({j["path"] for j in [*chosen, *([key] if key else [])]}) > 1:
            raise ValueError("Chỉ so sánh các bản của cùng một phim.")
        result = evaluate.compare([j["cues"] for j in chosen], key and key["cues"], start, end)
        for row, j in zip(result["rows"], chosen):
            row.update(id=j["id"], asr=j.get("asr", ""), seconds=j.get("seconds"))
        return result

    def set_watch(self, folder, prompt, asr=None, mt=None, temperature=None, lang=None):
        with self.lock:
            self.watch = None
            if folder:
                model = translation_models.find(mt)
                heat = translation_models.temperature(temperature, model)
                asr, lang = speech_models.choose(asr, lang)
                models = {"asr": asr, "lang": lang, "mt": model.id, "temperature": heat}
                self.watch = (folder, {"prompt": prompt, "mode": "movie"} | models)
            self.seen.clear()
            self.notice = ""
            self.wake.set()
        return self.status()

    def scan(self):
        with self.lock:
            if not self.watch or self.resting:
                return
            folder, body = self.watch
            paths = list(folder.glob("*.mp4"))
            for path in paths:
                if not path.is_file() or path.is_symlink():
                    continue
                sig = signature(path)
                previous, since = self.seen.get(path, (None, 0))
                if previous != sig:
                    self.seen[path] = (sig, time.monotonic())
                    continue
                if not sig[0] or time.monotonic() - since < 5:
                    continue
                if any(
                    j["path"] == str(path) and j["signature"] == sig for j in self.jobs.values()
                ):
                    continue
                try:
                    info = probe(path)
                    if info["subtitles"]:
                        self.seen[path] = (sig, float("inf"))
                        continue
                    track = default_track(info["audio"], body["lang"])
                    if track is None:
                        self.seen[path] = (sig, float("inf"))
                        self.notice = f"{path.name} · hãy mở phim để chọn luồng tiếng."
                        continue
                    self.add(body, path, track, sig)
                except (OSError, ValueError) as e:
                    self.notice = f"{path.name} · {e}"

    def loop(self):
        while not self.closed:
            self.wake.clear()
            try:
                self.scan()
            except (OSError, RuntimeError) as e:
                self.notice = str(e)
            with self.lock:
                if self.closed:
                    return
                queued = (j for j in self.jobs.values() if j["state"] == "queued")
                job = None if self.resting else next(queued, None)
                if job:
                    self.cancel.clear()
                    job.update(state="running", message="Đang chuẩn bị")
            if not job:
                self.wake.wait(6)
                continue
            try:
                self.process(job)
                state = "review" if job.get("sheet") == "drafted" else "done"
                left = len(job["cues"]) - len(in_film(job["cues"]))
                message = f"{len(job['cues'])} câu · " + (
                    "Hồ sơ phim đã soạn, chờ bạn duyệt"
                    if state == "review"
                    else "Chưa dịch"
                    if not any(c["vi"] for c in job["cues"])
                    else f"bỏ {left} câu cần kiểm tra"
                    if left
                    else "Chờ duyệt"
                )
            except Exception as exc:  # noqa: BLE001 - Isolate per-film failures so the queue can advance.
                state = "paused" if self.cancel.is_set() else "error"
                message = "Đã tạm dừng" if state == "paused" else str(exc) or type(exc).__name__
            with self.lock:
                job.update(state=state, message=message)
                if state == "done":
                    job["progress"] = 100
                if state != "paused":
                    self.resting = False  # It ended before the pause reached it.
                try:
                    if job["id"] in self.dropping:
                        self.dropping.discard(job["id"])
                        self.undo(job)
                    else:
                        self.persist(job)
                except OSError as e:
                    job.update(state="error", message=str(e))

    def process(self, j):
        path = Path(j["path"]) if j["path"] else None
        if path and signature(path) != j["signature"]:
            raise ValueError("Phim gốc đã thay đổi.")

        def report(message, ratio):
            with self.lock:
                j.update(message=message, progress=round(40 * ratio))

        folder = self.root / j["id"]
        if not j["cues"]:
            length = round(probe(path)["duration"] * 1000)
            began = time.monotonic()
            cues, used = recognize(
                path, j["track"], length, self.cancel, report, j.get("asr"), j.get("lang")
            )
            with self.lock:
                pending = list(range(len(cues))) if j.get("translate", True) else []
                j.update(used, cues=cues, pending=pending, total=len(pending))
                j["seconds"] = round(time.monotonic() - began)
                self.persist(j)
        cues = j["cues"]
        end = max(c["b"] for c in cues)
        write(folder / f"sub.{languages.spoken(cues)}.srt", make_srt(cues, "ja", 0, end))
        start = 40 if j["mode"] == "movie" else 0
        if j.get("sheet") == "wanted":
            j.update(message="Gemma 4 đang đọc lời thoại và soạn hồ sơ phim", progress=start)
            clear = [c for i, c in enumerate(cues) if not doubtful(cues, i)]
            text, checks = write_sheet(clear or cues, j["prompt"], self.cancel)
            with self.lock:
                j.update(notes=j["prompt"], prompt=text, checks=checks, sheet="drafted")
                j["starts"] = starts(cues)
                self.persist(j)
            return
        if j["pending"]:
            label = translation_models.find(j.get("mt")).label.partition(" · ")[0]
            j.update(message="Đang nạp " + label, progress=max(start, j["progress"]))
            # A model reads the film without its doubtful lines, so they cannot mislead it.
            wanted = set(j["pending"])
            rows = [c for i, c in enumerate(cues) if i in wanted or not doubtful(cues, i)]
            place = {c["id"]: k for k, c in enumerate(rows)}
            began = time.monotonic()
            try:
                with translator(
                    j.get("mt"), rows, j["prompt"], self.cancel, j.get("temperature")
                ) as model:
                    for batch in model.batches([place[cues[i]["id"]] for i in j["pending"]]):
                        if self.cancel.is_set():
                            raise InterruptedError
                        done = j["total"] - len(j["pending"])
                        j.update(
                            message=f"{label} · {done}/{j['total']} câu",
                            progress=start + round((99 - start) * done / j["total"]),
                        )
                        translate_batch(rows, batch, model, cues)
                        with self.lock:
                            j["pending"] = j["pending"][len(batch) :]
                            self.persist(j)
            finally:
                j["took"] = round(j.get("took", 0) + time.monotonic() - began)
        shown = in_film(cues)
        for key, name in (("vi", "sub.vi.srt"), ("full", "full.vi.srt")):
            if any(c[key].strip() for c in shown):
                write(folder / name, make_srt(shown, key, 0, end))

    def close(self):
        with self.lock:
            self.closed = True
            self.cancel.set()
            self.wake.set()
        self.worker.join()
