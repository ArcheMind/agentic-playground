"""Parse ANSWER lines and compare against gold."""

import re

ANSWER_RE = re.compile(r"^\s*ANSWER:\s*(.+?)\s*$", re.MULTILINE)


def extract_answer(text):
    if not text:
        return None
    matches = ANSWER_RE.findall(text)
    return matches[-1] if matches else None


def _norm_str(s):
    return re.sub(r"[\s'\"`.]+$", "", re.sub(r"^[\s'\"`]+", "", s)).casefold()


def _norm_idset(s):
    return {p.strip().strip("'\"`[]()").casefold()
            for p in re.split(r"[,\s]+", s) if p.strip().strip("'\"`[]()")}


def is_correct(answer, gold, answer_type):
    if answer is None:
        return False
    if answer_type == "number":
        m = re.search(r"-?\d+(?:\.\d+)?", answer.replace(",", ""))
        if not m:
            return False
        return abs(float(m.group()) - float(gold)) < 1e-6
    if answer_type == "idset":
        return _norm_idset(answer) == {g.casefold() for g in gold}
    return _norm_str(answer) == _norm_str(str(gold))
