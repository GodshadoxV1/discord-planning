import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta


class PlanningParseError(Exception):
    pass


@dataclass(frozen=True)
class ParsedCommand:
    action: str
    kind: str | None = None
    title: str | None = None
    local_start: datetime | None = None
    entry_id: int | None = None


_WEEKDAYS = {
    "lundi": 0,
    "mardi": 1,
    "mercredi": 2,
    "jeudi": 3,
    "vendredi": 4,
    "samedi": 5,
    "dimanche": 6,
}


def parse_message(text: str, today: date | None = None) -> ParsedCommand | None:
    today = today or date.today()
    if re.search(r"\b(ajoute|crée|cree|planifie)\b", text, re.IGNORECASE):
        return _parse_add(text, today)
    if re.search(r"\b(annule|supprime)\b", text, re.IGNORECASE):
        entry_id = _find_entry_id(text)
        if entry_id is None:
            raise PlanningParseError("Précise le numéro de l’élément à annuler.")
        return ParsedCommand(action="cancel", entry_id=entry_id)
    if re.search(r"\b(termine|finalise)\b", text, re.IGNORECASE):
        entry_id = _find_entry_id(text)
        if entry_id is None:
            raise PlanningParseError("Précise le numéro de l’élément à terminer.")
        return ParsedCommand(action="done", entry_id=entry_id)
    if re.search(r"\b(liste|montre|affiche|planning)\b", text, re.IGNORECASE):
        return ParsedCommand(action="list")
    return None


def _parse_add(text: str, today: date) -> ParsedCommand:
    kind_match = re.search(
        r"\b(rendez[- ]vous|rdv|t[âa]che)\b",
        text,
        re.IGNORECASE,
    )
    if kind_match is None:
        raise PlanningParseError("Précise « rendez-vous » ou « tâche ».")
    kind_text = kind_match.group(1).casefold()
    kind = "task" if re.fullmatch(r"t[âa]che", kind_text) else "appointment"
    date_match, date_value = _find_date(text, today)
    time_match, time_value = _find_time(text)
    if date_match is None or time_match is None or date_value is None or time_value is None:
        raise PlanningParseError(
            "Précise une date et une heure, par exemple « demain à 18h »."
        )
    spans = [
        match.start()
        for match in (date_match, time_match)
        if match.start() >= kind_match.end()
    ]
    title_end = min(spans) if spans else len(text)
    title = text[kind_match.end() : title_end].strip(" \t,;-: ")
    title = re.sub(r"^(?:pour|du|de)\s+", "", title, flags=re.IGNORECASE).strip()
    if not title:
        raise PlanningParseError("Précise un titre pour l’élément.")
    return ParsedCommand(
        action="add",
        kind=kind,
        title=title,
        local_start=datetime.combine(date_value, time_value),
    )


def _find_date(text: str, today: date) -> tuple[re.Match | None, date | None]:
    candidates: list[tuple[re.Match, date]] = []
    for match in re.finditer(r"\b\d{4}-\d{2}-\d{2}\b", text):
        try:
            value = datetime.strptime(match.group(0), "%Y-%m-%d").date()
        except ValueError:
            raise PlanningParseError("Date invalide. Utilise YYYY-MM-DD.") from None
        candidates.append((match, value))
    for match in re.finditer(r"\b\d{1,2}/\d{1,2}/\d{4}\b", text):
        try:
            value = datetime.strptime(match.group(0), "%d/%m/%Y").date()
        except ValueError:
            raise PlanningParseError("Date invalide. Utilise DD/MM/YYYY.") from None
        candidates.append((match, value))
    for match in re.finditer(r"\baujourd['’]hui\b", text, re.IGNORECASE):
        candidates.append((match, today))
    for match in re.finditer(r"\bdemain\b", text, re.IGNORECASE):
        candidates.append((match, today + timedelta(days=1)))
    weekday_pattern = r"\b(lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)\b(?:\s+prochain)?"
    for match in re.finditer(weekday_pattern, text, re.IGNORECASE):
        target = _WEEKDAYS[match.group(1).casefold()]
        delta = (target - today.weekday()) % 7
        if delta == 0 and "prochain" in match.group(0).casefold():
            delta = 7
        candidates.append((match, today + timedelta(days=delta)))
    if not candidates:
        return None, None
    match, value = min(candidates, key=lambda candidate: candidate[0].start())
    return match, value


def _find_time(text: str) -> tuple[re.Match | None, time | None]:
    candidates: list[tuple[re.Match, time]] = []
    for match in re.finditer(r"\b([01]?\d|2[0-3])h(?:([0-5]\d))?\b", text, re.IGNORECASE):
        candidates.append((match, time(int(match.group(1)), int(match.group(2) or 0))))
    for match in re.finditer(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", text):
        candidates.append((match, time(int(match.group(1)), int(match.group(2)))))
    if not candidates:
        return None, None
    match, value = min(candidates, key=lambda candidate: candidate[0].start())
    return match, value


def _find_entry_id(text: str) -> int | None:
    match = re.search(r"\b(\d+)\b", text)
    return int(match.group(1)) if match is not None else None
