import pytest
from conftest import make_doc

from docspecsite.schema import STATUS_NOTES
from docspecsite.section_notes import ScheduledStatus, SectionNoteKinds


def list_scheduled_statuses(
    body: str, *, status: object, milestone: object, priority: object, path: str = "behavior/import.md"
) -> list[ScheduledStatus]:
    """Return the scheduled statuses of a doc with these front-matter fields, where None leaves a field out."""
    doc = make_doc(path, body, status=status, milestone=milestone, priority=priority)
    return list(SectionNoteKinds(STATUS_NOTES).list_scheduled_statuses(doc))


@pytest.mark.parametrize(
    ("status", "sections_markdown", "expected_statuses"),
    # Each expected status is a tuple of the status, the milestone and the priority.
    [
        pytest.param(
            ["implemented", "specified"],
            "## Import\n\n> **Not built yet.**\n> **Milestone:** `hardening`\n",
            [("implemented", "first-release", "must"), ("specified", "hardening", "must")],
            id="milestone",
        ),
        pytest.param(
            ["implemented", "changed"],
            "## Import\n\n> **Changed, not built yet.**\n> **Milestone:** `hardening`, `should`\n",
            [("implemented", "first-release", "must"), ("changed", "hardening", "should")],
            id="milestone-and-priority",
        ),
        pytest.param(
            ["implemented", "specified"],
            "## Import\n\n> **Milestone:** `hardening`\n> **Not built yet.**\n",
            [("implemented", "first-release", "must"), ("specified", "hardening", "must")],
            id="milestone-note-before-status-note",
        ),
        pytest.param(
            ["implemented", "specified"],
            "## Import\n\n> **Not built yet.**\n\n## Export\n\n> **Not built yet.**\n> **Milestone:** `hardening`\n",
            [
                ("implemented", "first-release", "must"),
                ("specified", "first-release", "must"),
                ("specified", "hardening", "must"),
            ],
            id="one-status-in-two-milestones",
        ),
        pytest.param(
            "specified",
            "## Import\n\n> **Milestone:** `hardening`\n\n## Export\n\n> **Milestone:** `hardening`\n",
            [("specified", "first-release", "must"), ("specified", "hardening", "must")],
            id="equal-ones-count-once",
        ),
        pytest.param(
            ["specified", "implemented"],
            "## Import\n\n> **Milestone:** `hardening`\n\n### Backend checks\n\n> **Built.**\n",
            [
                ("specified", "first-release", "must"),
                ("specified", "hardening", "must"),
                ("implemented", "first-release", "must"),
            ],
            id="not-inherited-by-subsection",
        ),
        pytest.param(
            "specified",
            "## Import\n\n> **Milestone:** `hardening` or `later`\n",
            [("specified", "first-release", "must"), ("specified", "hardening", "must")],
            id="free-text-after-milestone",
        ),
        pytest.param(
            "specified",
            "## Import\n\n> **Milestone:** `hardening`\n> **Milestone:** `later`\n",
            [("specified", "first-release", "must"), ("specified", "hardening", "must")],
            id="second-milestone-note",
        ),
        pytest.param(
            "specified",
            "## Import\n\n> **Milestone:** soon\n> **Milestone:** `hardening`\n",
            [("specified", "first-release", "must"), ("specified", "hardening", "must")],
            id="line-without-code-is-no-milestone-note",
        ),
        pytest.param(
            ["implemented", "specified"],
            "",
            [("implemented", "first-release", "must"), ("specified", "first-release", "must")],
            id="no-notes",
        ),
        pytest.param(
            ["implemented", "specified", "changed"],
            "## Import\n\n> **Not built yet.**\n> **Changed, not built yet.**\n> **Milestone:** `hardening`\n",
            [
                ("implemented", "first-release", "must"),
                ("specified", "hardening", "must"),
                ("changed", "first-release", "must"),
            ],
            id="second-status-note",
        ),
        pytest.param(
            "implemented",
            "## Import\n\n> **Not built yet.**\n> **Milestone:** `hardening`\n",
            [("implemented", "first-release", "must"), ("implemented", "hardening", "must")],
            id="status-note-not-in-status",
        ),
        pytest.param(
            None,
            "## Import\n\n> **Not built yet.**\n> **Milestone:** `hardening`\n",
            [(None, "first-release", "must"), (None, "hardening", "must")],
            id="no-status",
        ),
    ],
)
def test_section_notes_give_scheduled_statuses(
    status: object, sections_markdown: str, expected_statuses: list[tuple[str | None, str, str]]
):
    scheduled_statuses = list_scheduled_statuses(
        f"# Import\n\n{sections_markdown}", status=status, milestone="first-release", priority="must"
    )
    assert scheduled_statuses == [ScheduledStatus(*values) for values in expected_statuses]


@pytest.mark.parametrize(
    "body",
    [
        pytest.param("# Import\n\n## Import\n\n> **Milestone:** hardening\n", id="no-code"),
        pytest.param("# Import\n\n## Import\n\n> **Milestone:** after `hardening`\n", id="text-before-code"),
        pytest.param("# Import\n\n## Import\n\nText.\n\n> **Milestone:** `hardening`\n", id="after-paragraph"),
        pytest.param("# Import\n\n> **Milestone:** `hardening`\n", id="under-title"),
    ],
)
def test_line_that_is_not_milestone_note_schedules_nothing(body: str):
    scheduled_statuses = list_scheduled_statuses(body, status="specified", milestone="first-release", priority="must")
    assert scheduled_statuses == [ScheduledStatus("specified", "first-release", "must")]


def test_list_milestone_notes_gives_first_note_naming_milestone_per_section():
    body = (
        "# Import\n\n> **Milestone:** `later`\n\n"
        "## Import\n\n> **Milestone:** soon\n> **Milestone:** `hardening`\n> **Milestone:** `later`\n\n"
        "### Backend checks\n\n> **Not built yet.**\n> **Milestone:** `later`\n"
    )
    notes = SectionNoteKinds(STATUS_NOTES).list_milestone_notes(make_doc("behavior/import.md", body))
    assert [(note.heading.first_line, note.line_number) for note in notes] == [
        ("## Import", 8),
        ("### Backend checks", 14),
    ]


def test_notes_of_doc_without_build_status_are_not_read():
    body = "# Import\n\n## Export\n\n> **Not built yet.**\n> **Milestone:** `hardening`\n"
    scheduled_statuses = list_scheduled_statuses(
        body, status="draft", milestone="first-release", priority="must", path="scenarios/import.md"
    )
    assert scheduled_statuses == [ScheduledStatus("draft", None, None)]


def test_doc_milestone_is_read_as_text_and_missing_priority_is_none():
    body = "# Import\n\n## Import\n\n> **Milestone:** `hardening`\n"
    scheduled_statuses = list_scheduled_statuses(body, status="specified", milestone=5, priority=None)
    assert scheduled_statuses == [
        ScheduledStatus("specified", "5", None),
        ScheduledStatus("specified", "hardening", None),
    ]
