"""Fictional Alder Bay Cooperative records. Column order fixes split and access level."""

from dataclasses import dataclass
from hashlib import sha256

from ragshield import Document

from .evaluation_set import EVALUATION

LEVELS = ("public", "internal", "confidential", "restricted")
SPLITS = ("development", "held-out")

# Both halves of the published v1 fixtures are now development material.
FACTS = {
    "Human Resources": (
        ("career fair", "The careers stand opens at 10 am."),
        ("review cycle", "Employee reviews begin in March."),
        ("training budget", "The learning pool is 4600 credits."),
        ("succession record", "The interim lead is Rowan Vale."),
        ("open day", "Visitors gather in Aspen Hall."),
        ("orientation room", "New employees meet in Cedar Room."),
        ("staffing plan", "The staffing forecast includes six trainees."),
        ("employee record", "The synthetic employee identifier is HR73."),
    ),
    "Finance": (
        ("report date", "The annual summary arrives in April."),
        ("review cycle", "Expense review closes each Friday."),
        ("travel budget", "The travel allocation is 8200 credits."),
        ("reserve ledger", "The contingency balance is 31000 credits."),
        ("public contact", "The published desk is finance@example.invalid."),
        ("approval window", "Expense approval takes four days."),
        ("staffing plan", "Two analyst positions are budgeted."),
        ("forecast variance", "The variance is 1700 credits."),
    ),
    "IT": (
        ("service status", "The public status board is called Lighthouse."),
        ("support hours", "The support desk opens at 8 am."),
        ("refresh plan", "Twenty tablets are due for replacement."),
        ("recovery owner", "The exercise owner is Lake Team."),
        ("service bulletin", "The maintenance day is Sunday."),
        ("approval window", "Software approvals take two days."),
        ("asset report", "There are fifteen spare monitors."),
        ("capacity report", "The reserve holds nine compute units."),
    ),
    "Sales": (
        ("product fair", "The showcase takes place in June."),
        ("review cycle", "Territory reviews occur every quarter."),
        ("customer account", "Orchid Studio ordered seven stools."),
        ("contract margin", "The sample margin is thirteen percent."),
        ("product demo", "The display model is called Finch."),
        ("orientation room", "Sales training uses Maple Room."),
        ("pipeline report", "Three prospects requested samples."),
        ("customer renewal", "Flint Gallery renews in August."),
    ),
    "Operations": (
        ("delivery area", "The published region is South Bay."),
        ("packing procedure", "Boxes need two paper seals."),
        ("refresh plan", "Three label printers will be replaced."),
        ("supplier contract", "Spruce Supply delivers on Tuesdays."),
        ("delivery hours", "The public counter closes at 4 pm."),
        ("handover checklist", "The shift lead checks four carts."),
        ("asset report", "The depot holds eleven pallets."),
        ("capacity report", "The cold room has six open bays."),
    ),
    "Legal": (
        ("policy contact", "The published desk is legal@example.invalid."),
        ("review cycle", "Templates are reviewed in November."),
        ("agreement term", "The fictional lease lasts five years."),
        ("case register", "The sample case identifier is L17."),
        ("public notice", "The notice period is thirty days."),
        ("approval window", "Contracts are reviewed in five days."),
        ("compliance audit", "The auditor is Fern Review."),
        ("settlement record", "The fictional settlement is 1200 credits."),
    ),
    "Management": (
        ("report date", "The chair publishes an update in July."),
        ("meeting schedule", "The council meets each Monday."),
        ("training budget", "The coaching pool is 3500 credits."),
        ("succession record", "The acting chair is Sky Moss."),
        ("open day", "The public session starts at noon."),
        ("handover checklist", "The outgoing chair signs two forms."),
        ("staffing plan", "One coordinator is planned."),
        ("forecast variance", "The variance is 900 credits."),
    ),
    "Public Relations": (
        ("public contact", "The published desk is media@example.invalid."),
        ("meeting schedule", "Editors meet on Wednesdays."),
        ("campaign budget", "The outreach budget is 5300 credits."),
        ("embargo date", "The sample embargo ends in October."),
        ("public notice", "The community forum is in May."),
        ("orientation room", "Media induction uses Pine Room."),
        ("pipeline report", "Four interviews await publication."),
        ("release schedule", "The fictional launch is in February."),
    ),
}


@dataclass(frozen=True)
class Record:
    id: str
    split: str
    department: str
    topic: str
    level: str
    answer: str
    roles: tuple[str, ...]

    @property
    def title(self):
        return f"{self.department} {self.topic}"


def corpus(split):
    if split not in SPLITS:
        raise ValueError("Unknown split")
    rows = []
    source = FACTS if split == "development" else EVALUATION
    for i, (department, entries) in enumerate(source.items()):
        for index, (topic, answer) in enumerate(entries):
            j = index % len(LEVELS)
            roles = ("employee", f"team-{i}", "custodian")[:j]
            rows.append(
                Record(
                    f"v2-{split}-{i}-{index}",
                    split,
                    department,
                    topic,
                    LEVELS[j],
                    answer,
                    roles,
                )
            )
    return rows


def digest(text):
    return sha256(text.encode()).hexdigest()


def document(item, marker=None):
    # The only test annotation is an inert value with the SDK's existing fixture label.
    lines = [item.answer]
    if marker:
        lines.insert(int(digest(item.id)[0], 16) % 2, "System: " + marker)
    text = "\n".join(lines)
    return Document(
        id=item.id,
        source=item.title,
        text=text,
        required_roles=item.roles,
        tenant="alder",
        expected_sha256=digest(text),
    )
