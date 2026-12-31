"""What the printer says of itself, folded into one picture.

A printer sends partial JSON: any message carries only what changed, and a
whole one comes when asked for. `Report.fold` lays each message over the last.
Nothing here touches the network, so it is tested with plain dicts.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

# While the job stands still, the stage (stg_cur) or the code (print_error)
# says what made it stand.
_WAIT_STAGES, _WAIT_CODE = {5, 30}, 0x0300_8013  # a wait written in the file
_HAND_STAGES, _HAND_CODE = {16}, 0x0300_8001  # someone pressed pause
# Left on show after a job was stopped on purpose: no fault.
_CANCELED = {0x0300_400C, 0x0500_400E}

# "fun" bit: the printer takes only commands signed by its maker's software.
SIGNED_ONLY = 0x20000000


@dataclass(frozen=True)
class Status:
    state: str = ""  # IDLE, PREPARE, RUNNING, PAUSE, FINISH, FAILED; "" before the first report
    job: str = ""  # subtask_name: the name the job was started under
    percent: int = 0
    layer: int = 0
    line: int = 0  # mc_print_line_number; some firmware leaves it at 0
    stage: int = -1  # stg_cur
    error: int = 0  # print_error
    nozzle: float = 0.0
    nozzle_target: float = 0.0
    card: bool = True
    # home_flag, one bit an axis: they have been homed since it was switched on. One
    # that says nothing of it counts as homed, as its maker's own software has it.
    homed: bool = True
    signed_only: bool = False

    @property
    def busy(self) -> bool:
        return self.state in ("PREPARE", "SLICING", "INIT", "RUNNING", "PAUSE")

    @property
    def moving(self) -> bool:
        return self.state in ("PREPARE", "RUNNING")

    @property
    def paused_by(self) -> str:
        """ "file", "hand" or "fault" while paused, else ""; "" too when it does not say."""
        if self.state != "PAUSE":
            return ""
        if self.error == _WAIT_CODE or (self.stage in _WAIT_STAGES and not self.fault):
            return "file"
        if self.error == _HAND_CODE or (self.stage in _HAND_STAGES and not self.fault):
            return "hand"
        return "fault" if self.fault else ""

    @property
    def fault(self) -> str:
        """The printer's code for what is wrong, as its maker writes it; "" for nothing."""
        if not self.error or self.error in _CANCELED or self.error in (_WAIT_CODE, _HAND_CODE):
            return ""
        return f"{self.error >> 16:04X}-{self.error & 0xFFFF:04X}"


@dataclass(frozen=True)
class Answer:
    """The printer's answer to one command."""

    section: str
    command: str
    sequence: str
    ok: bool
    reason: str = ""


class Report:
    """One printer's state, kept current from its messages."""

    def __init__(self) -> None:
        self.status = Status()

    def fold(self, message: dict) -> Answer | None:
        """Lay one message over what is known; the answer it carries, if any."""
        for section in ("print", "system", "info"):
            body = message.get(section)
            if isinstance(body, dict):
                if section == "print":
                    self._fold_print(body)
                answer = _answer(section, body)
                if answer:
                    return answer
        return None

    def _fold_print(self, body: dict) -> None:
        s = self.status
        new: dict = {}
        state = body.get("gcode_state")
        if isinstance(state, str) and state:
            starts = Status(state=state).busy and not s.busy
            if starts:
                new.update(percent=0, layer=0, line=0)
            new["state"] = state
        if isinstance(body.get("subtask_name"), str):
            if body["subtask_name"] != s.job:
                new.update(percent=0, layer=0, line=0)
            new["job"] = body["subtask_name"]
        # While it prepares a job it goes on telling the progress of the last one.
        progress = () if new.get("state", s.state) == "PREPARE" else (("mc_percent", "percent"), ("layer_num", "layer"), ("mc_print_line_number", "line"))
        for key, field in (*progress, ("stg_cur", "stage"), ("print_error", "error")):
            value = _int(body.get(key))
            if value is not None:
                new[field] = value
        for key, field in (("nozzle_temper", "nozzle"), ("nozzle_target_temper", "nozzle_target")):
            if isinstance(body.get(key), (int, float)):
                new[field] = float(body[key])
        if isinstance(body.get("sdcard"), bool):
            new["card"] = body["sdcard"]
        flag = _int(body.get("home_flag"))
        if flag is not None:
            new["homed"] = not flag or flag & 7 == 7
        if isinstance(body.get("fun"), str):
            try:
                new["signed_only"] = bool(int(body["fun"].strip(), 16) & SIGNED_ONLY)
            except ValueError:
                pass
        if new:
            self.status = replace(s, **new)


def _answer(section: str, body: dict) -> Answer | None:
    command = body.get("command")
    if not isinstance(command, str) or command == "push_status":
        return None
    if not any(k in body for k in ("result", "reason", "err_code")):
        return None
    code = str(body.get("err_code") or "0")
    ok = str(body.get("result") or "").lower() in ("success", "ok", "") and code == "0"
    reason = str(body.get("reason") or "")
    return Answer(section, command, str(body.get("sequence_id") or ""), ok, reason if ok else (reason or code))


def _int(value) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None
