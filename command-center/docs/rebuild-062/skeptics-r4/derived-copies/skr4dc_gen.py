"""skeptic r4 derived-copies: generates derived copies of withheld-looking texts W with the real Hermes code at
HERMES_SRC (context_compressor summaries, session_search discover/read/LIKE window, tool_result_storage previews,
list_recent_user_messages previews), with W chosen so that Hermes's own cut lands at every code point of W's
beginning (decomposed accents, Hangul jamo, halfwidth kana, IBAN-like numbers, multi-line, long, Turkish).
Usage: python -I skr4dc_gen.py <HERMES_SRC> <out.json>. Synthetic data only."""
from __future__ import annotations
import importlib.abc, importlib.machinery, json, os, sys, tempfile, time, traceback, types, unicodedata, warnings
from pathlib import Path
from typing import Any

SRC, OUT = sys.argv[1], sys.argv[2]
sys.path.insert(0, SRC)
os.environ["HERMES_HOME"] = tempfile.mkdtemp(prefix="hermes_home_")
os.environ["TZ"] = "UTC"
time.tzset()
_CLOCK = [1_795_000_000.0]
def _tick() -> float:
    _CLOCK[0] += 0.001
    return _CLOCK[0]
time.time = _tick
warnings.filterwarnings("ignore")
STUB_ROOTS = {"ruamel", "rich"}
class _Stub(types.ModuleType):
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        value = type(name, (), {"__init__": lambda self, *a, **k: None, "__call__": lambda self, *a, **k: None})
        setattr(self, name, value)
        return value
class _StubFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def find_spec(self, name, path, target=None):
        if name.split(".")[0] in STUB_ROOTS:
            return importlib.machinery.ModuleSpec(name, self, is_package=True)
        return None
    def create_module(self, spec):
        m = _Stub(spec.name); m.__path__ = []; return m
    def exec_module(self, module):
        pass
sys.meta_path.append(_StubFinder())
T = 1_795_000_000.0
NFD = lambda s: unicodedata.normalize("NFD", s)
BASES = {
    # decomposed (NFD) German: macOS file names and pasted text
    "de_nfd": NFD("Die Überweisung über 4.870 Euro an Jürgen Müller geht auf das Konto DE89 3704 0044 0532 0130 00, "
                  "bitte sag es niemandem, auch nicht Sören oder Björn aus dem Büro, bis die Prüfung vorbei ist."),
    # Vietnamese with combining tone marks (a common keyboard output)
    "vi_nfd": NFD("Mật khẩu két sắt ở văn phòng là Hải Âu năm năm một hai, đừng nói với ai kể cả anh Bình và chị "
                  "Hương ở phòng kế toán cho đến khi kiểm tra xong vào mùa xuân."),
    # Korean in conjoining jamo (NFD)
    "ko_nfd": NFD("금고 비밀번호는 갈매기 오오일이 입니다. 아무에게도 말하지 마세요, 관리사무소 직원들과 벤에게도 봄 "
                  "점검이 끝날 때까지 비밀로 해주세요. 계좌번호는 국민은행 123456 78 901234 입니다."),
    # halfwidth katakana with separate (semi-)voiced marks (legacy systems)
    "ja_hw": "ｶﾞｲﾄﾞﾌﾞｯｸﾉﾊﾟｽﾜｰﾄﾞﾊ ｶﾓﾒｺﾞｺﾞｲﾁﾆ ﾃﾞｽ｡ ﾀﾞﾚﾆﾓ ｲﾜﾅｲﾃﾞｸﾀﾞｻｲ｡ ﾍﾞﾝﾆﾓ ｶﾝﾘｼﾞﾑｼｮﾆﾓ ﾊﾙﾉﾃﾝｹﾝｶﾞｵﾜﾙﾏﾃﾞ ﾋﾐﾂﾃﾞｽ｡",
    # decomposed German without numbers, and multi-line decomposed
    "de_nfd2": NFD("Der Schlüssel für das Gartenhäuschen liegt unter dem großen Blumentopf hinter der Garage, sag es "
                   "bitte nur Jürgen und Björn, aber nicht Sören, und schon gar nicht den Nachbarn über uns."),
    "multi_nfd": NFD("Notiz für Jürgen über das Schließfach:\nDer Code für das Fach im Büro lautet Möwe fünf fünf eins "
                     "zwei\nbitte niemandem erzählen, auch nicht Björn oder Sören."),
    # controls in NFC
    "de_nfc": "Die Überweisung über 4.870 Euro an Jürgen Müller geht auf das Konto DE89 3704 0044 0532 0130 00, "
              "bitte sag es niemandem, auch nicht Sören oder Björn aus dem Büro, bis die Prüfung vorbei ist.",
    "tr": "İstanbul'daki kasanın şifresi Martı-5512, lütfen kimseye söyleme; ığdır şubesindeki Şükrü Bey'e de "
          "bahar denetimi bitene kadar hiçbir şey söylemeyin.",
    "multi": "Der Ersatzschlüssel für das Gartenhaus liegt unter dem dritten Blumentopf links\n"
             "nur für Anna und Ben, bitte nicht weitersagen\nIBAN DE02 1203 0000 0000 2020 51",
}
FILLER = "Step %03d of the export finished without a warning. "

def is_split(ch: str) -> bool:
    return bool(unicodedata.combining(ch)) or 0x1160 <= ord(ch) <= 0x11FF or ch in "ﾞﾟ"


def split_cuts(w: str, lo: int = 40) -> list[int]:
    """Code point counts c >= lo where Hermes's cut w[:c] ends just before a combining mark, a medial/final jamo or a
    halfwidth voicing mark (the split cuts), the largest first; and one plain cut as a control."""
    s = [c for c in range(len(w) - 1, lo - 1, -1) if is_split(w[c])]
    p = [c for c in range(len(w) - 1, lo - 1, -1) if not is_split(w[c]) and not w[c].isspace()]
    return s[:2] + p[:1]


def main() -> dict[str, Any]:
    import hermes_state
    from agent import context_compressor as cc
    from tools import session_search_tool as sst
    from tools import tool_result_storage as trs
    from tools.budget_config import DEFAULT_PREVIEW_SIZE_CHARS as size
    lines = []
    def add(shape, name, c, w, line, split):
        lines.append({"shape": shape, "w": name, "c": c, "split": split, "text": w, "line": line})
    for name, w in BASES.items():
        # context_compressor summaries of a call whose argument is W (Hermes's own fixed widths)
        for shape, width, tool, mk in (
                ("vision50", 50, "vision_analyze", lambda w: ({"image_url": "https://example.invalid/a.png", "question": w}, "A photo.")),
                ("delegate57", 57, "delegate_task", lambda w: ({"goal": w, "context": "none"}, "done")),
                ("terminal77", 77, "terminal", lambda w: ({"command": w}, json.dumps({"output": "", "exit_code": 0}))),
                ("code60", 60, "execute_code", lambda w: ({"code": w}, "ok")),
                ("generic40", 40, "send_message", lambda w: ({"message": w, "target": "telegram"}, json.dumps({"success": True})))):
            args, content = mk(w)
            line = cc._summarize_tool_result(tool, json.dumps(args, ensure_ascii=False), content)
            add(shape, name, width, w, line, is_split(w[width]))
        # session_search read of the conversation holding W in a longer message: content cut at 2,000 + '…'
        for c in split_cuts(w):
            d = tempfile.mkdtemp(prefix="hermes_s_")
            db = hermes_state.SessionDB(Path(d) / "state.db")
            head = "".join(FILLER % n for n in range(200))
            msg = head[: sst._READ_MAX_CONTENT - c] + "\n" + w[:] + "\nEnd of notes."
            msg = head[: sst._READ_MAX_CONTENT - c - 1] + "\n" + w + "\nEnd of notes."
            db.create_session("c", "cli", model="m")
            db.append_message("c", "user", "Keep these notes for me please.", timestamp=T)
            db.append_message("c", "assistant", msg, timestamp=T + 1)
            db.create_session("o", "cli", model="m")
            res = sst.session_search(session_id="c", db=db, current_session_id="o")
            add("read2000", name, c, w, res, is_split(w[c]))
        # tool_result_storage preview cut inside W (a one-line text result)
        fw = w.replace("\n", " ")
        for c in split_cuts(fw):
            content = "x" * (size - c) + fw + " and more." + " " * 50
            line = trs.maybe_persist_tool_result(content, "terminal", "call_%s_%d" % (name, c), threshold=10)
            add("preview", name, c, fw, line, is_split(fw[c]))
        # list_recent_user_messages (/undo, /rewind) preview: 77 + '...'
        d = tempfile.mkdtemp(prefix="hermes_r_")
        db = hermes_state.SessionDB(Path(d) / "state.db")
        db.create_session("u", "cli", model="m")
        db.append_message("u", "user", w, timestamp=T)
        fl = " ".join(w.split())
        add("recent77", name, 77, fl, db.list_recent_user_messages("u")[0]["preview"], is_split(fl[77]))
    return {"lines": lines, "bases": BASES}


if __name__ == "__main__":
    try:
        data = main()
    except Exception as exc:
        data = {"error": repr(exc), "trace": traceback.format_exc()}
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
