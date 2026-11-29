"""
Reads a model's own list of fields, for pages and export files.

What lives here: helpers that turn a row into labels and values, in the order the model lists its
fields. A field added to a model therefore appears on its detail page and in the exports by itself.
Who calls it: expenses/views.py for detail pages, and reports/exports.py for export files.
What it must never do: show the id or the timestamps. A foreign key is shown with str(), which for
a user is the username, so emails never appear.
"""

from datetime import date
from typing import Any

from django.db import models
from django.utils.dateformat import format as format_date
from django.utils.text import capfirst

# Every model here has these, and they are not something a person needs to read.
HIDDEN_FIELD_NAMES = frozenset({"id", "created_at", "updated_at"})
DISPLAY_DATE_FORMAT = "j M Y"


def get_display_fields(
    model: type[models.Model], hidden: frozenset[str] = frozenset()
) -> list[models.Field]:
    """Return the fields of a model that people should see, in the order the model lists them."""
    skipped = HIDDEN_FIELD_NAMES | hidden
    return [field for field in model._meta.concrete_fields if field.name not in skipped]


def get_field_label(field: models.Field) -> str:
    """Return a field's label, such as "Payment method" for payment_method."""
    return capfirst(field.verbose_name)


def get_field_value(instance: models.Model, field: models.Field) -> Any:
    """
    Return one field's value, ready for an export file.

    Choices give their label and foreign keys give str() of the row. Other values keep their type,
    so a spreadsheet gets real dates and numbers.
    """
    if field.choices:
        return getattr(instance, f"get_{field.name}_display")()
    if field.is_relation:
        related = getattr(instance, field.name)
        return "" if related is None else str(related)
    return getattr(instance, field.attname)


def get_field_texts(
    instance: models.Model, hidden: frozenset[str] = frozenset()
) -> list[tuple[str, str]]:
    """
    Return (label, text) for each field worth showing on a page. Empty values are left out.

    Example:
        An expense gives [("Description", "With the team"), ("Amount", "250.50"),
        ("Date", "5 Nov 2026"), ("Category", "Food"), ...]
    """
    texts = []
    for field in get_display_fields(type(instance), hidden):
        value = get_field_value(instance, field)
        if value is None or value == "":
            continue
        text = format_date(value, DISPLAY_DATE_FORMAT) if isinstance(value, date) else str(value)
        texts.append((get_field_label(field), text))
    return texts
