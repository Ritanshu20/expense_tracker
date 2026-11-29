"""Forms that choose the period of a report. Used by reports/views.py."""

from django import forms
from django.core.exceptions import ValidationError

from config.forms import BootstrapFormMixin


class ReportDateForm(BootstrapFormMixin, forms.Form):
    """Any day in the period. An empty value means today."""

    date = forms.DateField(required=False, label="Any day in the period")


class CustomReportForm(BootstrapFormMixin, forms.Form):
    """A start and an end date. Both are included in the report."""

    date_from = forms.DateField(label="From")
    date_to = forms.DateField(label="To")

    def clean(self) -> dict:
        cleaned_data = super().clean()
        date_from = cleaned_data.get("date_from")
        date_to = cleaned_data.get("date_to")
        if date_from and date_to and date_from > date_to:
            raise ValidationError("The start date cannot be after the end date.")
        return cleaned_data
