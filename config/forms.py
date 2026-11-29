"""Form helpers shared by the apps."""

from django import forms

# The only format a browser's date input can show.
HTML_DATE_FORMAT = "%Y-%m-%d"


class BootstrapFormMixin:
    """Adds Bootstrap's CSS classes to every field of a form, and a date picker to date fields."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            # A date field added to a model gets the browser's date picker with no extra code.
            if isinstance(field, forms.DateField):
                field.widget = forms.DateInput(attrs={"type": "date"}, format=HTML_DATE_FORMAT)
            css_class = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
            field.widget.attrs.setdefault("class", css_class)
