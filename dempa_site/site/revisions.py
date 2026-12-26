"""Public revision notes for the download links and the manuscript detail page."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from dempa_site.dates import parse_iso_datetime
from dempa_site.manifests.model import Paper

JAPAN_TIME = timezone(timedelta(hours=9))
LABELS = {"revision": "改訂", "correction": "訂正", "addendum": "追記"}


@dataclass(frozen=True)
class RevisionNote:
    date: datetime
    label: str
    summary: str
    anchor: str = ""


def japan_date(value: str) -> datetime:
    instant = parse_iso_datetime(value)
    if instant.tzinfo is None:
        return instant.replace(tzinfo=JAPAN_TIME)
    return instant.astimezone(JAPAN_TIME)


def public_revisions(paper: Paper) -> list[RevisionNote]:
    notes = [
        RevisionNote(japan_date(item.recorded_at), LABELS[item.kind], item.summary, item.anchor)
        for item in paper.corrections
    ]
    notes.extend(
        RevisionNote(japan_date(event.recorded_at), LABELS[event.kind], event.summary)
        for event in paper.history if event.kind in LABELS
    )
    public_files = {entry.path: entry.label or entry.path for entry in paper.files
                    if entry.public and entry.role != "derived-html"}
    for change in paper.approved_changes:
        files = [public_files[item.path] for item in change.files if item.path in public_files]
        if files:
            # Internal approval reasons can describe private material. Use the
            # names already displayed on the public download page.
            summary = "更新したファイル：" + "、".join(dict.fromkeys(files))
            notes.append(RevisionNote(japan_date(change.approved_at), "改訂", summary))
    return sorted(notes, key=lambda note: note.date, reverse=True)


def revision_link(paper: Paper, paper_prefix: str) -> str:
    notes = public_revisions(paper)
    if not notes:
        return ""
    date = notes[0].date.date().isoformat()
    return (f'<a class="revision-link" href="{paper_prefix}#corrections-title">'
            f'最終改訂 <time datetime="{date}">{date}</time>・変更点</a>')
