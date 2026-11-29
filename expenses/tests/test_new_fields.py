"""
Tests that keep "a new field needs only the model" true.

A field added to a model must reach the forms, the API, the detail pages and the exports with no
other code. These tests fail if someone goes back to a hand-written list of fields, and they fail
when a new foreign key would let users pick other people's rows.
"""

from datetime import date
from decimal import Decimal

from django import forms
from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse
from rest_framework import serializers

from expenses.display import get_field_label, get_field_texts
from expenses.forms import BudgetForm, CategoryForm, ExpenseForm, SettlementPaymentForm
from expenses.models import Budget, Category, Expense, SettlementPayment
from expenses.serializers import ExpenseSerializer
from reports.exports import EXPORT_HEADERS

from .helpers import create_personal_expense, create_user, default_category

SYSTEM_FIELD_NAMES = {"id", "created_at", "updated_at"}
# Each model form, its model, and the fields that come from the logged-in user instead.
MODEL_FORMS = (
    (ExpenseForm, Expense, {"created_by"}),
    (CategoryForm, Category, {"owner"}),
    (BudgetForm, Budget, {"user"}),
    (SettlementPaymentForm, SettlementPayment, {"from_user", "to_user", "created_by"}),
)
# Foreign keys users can pick, whose choices the form and serializer limit to the user's own rows.
# SAFETY: a new foreign key must have its choices limited the same way before it is added here.
LIMITED_FOREIGN_KEYS = {"category"}


def editable_field_names(model, owner_fields: set[str]) -> set[str]:
    """Return the model fields a person may type in."""
    return {
        field.name
        for field in model._meta.concrete_fields
        if field.editable and field.name not in SYSTEM_FIELD_NAMES | owner_fields
    }


def expense_serializer() -> ExpenseSerializer:
    request = RequestFactory().get("/")
    request.user = AnonymousUser()
    return ExpenseSerializer(context={"request": request})


class FieldsComeFromTheModelTests(SimpleTestCase):
    def test_every_editable_model_field_is_on_its_form(self):
        """A field added to a model appears on the form with no change to the form."""
        for form_class, model, owner_fields in MODEL_FORMS:
            with self.subTest(form=form_class.__name__):
                missing = editable_field_names(model, owner_fields) - set(form_class.base_fields)
                self.assertEqual(missing, set())

    def test_owner_fields_are_never_on_a_form(self):
        """SAFETY: nobody can type in who owns a row."""
        for form_class, _model, owner_fields in MODEL_FORMS:
            with self.subTest(form=form_class.__name__):
                self.assertEqual(owner_fields & set(form_class.base_fields), set())

    def test_every_editable_expense_field_can_be_sent_to_the_api(self):
        """A field added to Expense reaches the API with no change to the serializer."""
        writable = {
            name for name, field in expense_serializer().get_fields().items() if not field.read_only
        }

        self.assertEqual(editable_field_names(Expense, {"created_by"}) - writable, set())

    def test_the_creator_is_read_only_in_the_api(self):
        """SAFETY: nobody can create an expense in someone else's name."""
        self.assertTrue(expense_serializer().get_fields()["created_by"].read_only)

    def test_every_expense_field_is_an_export_column(self):
        """A field added to Expense becomes a column in CSV, Excel and PDF."""
        for field in Expense._meta.concrete_fields:
            if field.name in SYSTEM_FIELD_NAMES:
                continue
            with self.subTest(field=field.name):
                self.assertIn(get_field_label(field), EXPORT_HEADERS)


class ForeignKeySafetyTests(SimpleTestCase):
    def test_every_foreign_key_on_a_form_has_limited_choices(self):
        """SAFETY: an unlimited foreign key would list every row of its table, from every user."""
        for form_class, _model, _owner_fields in MODEL_FORMS:
            for name, field in form_class.base_fields.items():
                if isinstance(field, forms.ModelChoiceField):
                    with self.subTest(form=form_class.__name__, field=name):
                        self.assertIn(
                            name,
                            LIMITED_FOREIGN_KEYS,
                            "Limit this field's choices to the user's own rows in the form's "
                            "__init__, then add it to LIMITED_FOREIGN_KEYS.",
                        )

    def test_every_foreign_key_in_the_api_has_limited_choices(self):
        """SAFETY: the same rule for API input, where an unlimited id would reach any row."""
        for name, field in expense_serializer().get_fields().items():
            if isinstance(field, serializers.RelatedField) and not field.read_only:
                with self.subTest(field=name):
                    self.assertIn(
                        name,
                        LIMITED_FOREIGN_KEYS,
                        "Limit this field's queryset in ExpenseSerializer.get_fields(), then add "
                        "it to LIMITED_FOREIGN_KEYS.",
                    )


class DisplayTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.rahul = create_user("rahul")

    def test_field_texts_use_labels_dates_choices_and_names(self):
        """Choices show their label, a foreign key its name, and dates a short readable form."""
        expense = create_personal_expense(
            self.rahul,
            title="Lunch",
            amount=Decimal("250.50"),
            date=date(2026, 11, 5),
            category=default_category("Food"),
            payment_method="upi",
        )

        texts = dict(get_field_texts(expense))

        self.assertEqual(texts["Title"], "Lunch")
        self.assertEqual(texts["Amount"], "250.50")
        self.assertEqual(texts["Date"], "5 Nov 2026")
        self.assertEqual(texts["Category"], "Food")
        self.assertEqual(texts["Payment method"], "UPI")
        self.assertEqual(texts["Created by"], "rahul")

    def test_empty_values_and_system_fields_are_left_out(self):
        """An empty description and the id or timestamps are not shown."""
        expense = create_personal_expense(self.rahul, description="")

        labels = [label for label, _text in get_field_texts(expense)]

        for hidden in ("Description", "Id", "ID", "Created at", "Updated at"):
            with self.subTest(label=hidden):
                self.assertNotIn(hidden, labels)

    def test_detail_page_shows_every_field_with_a_value(self):
        """The expense page lists the fields from the model."""
        expense = create_personal_expense(self.rahul, description="With the team")
        self.client.force_login(self.rahul)

        response = self.client.get(reverse("expense_detail", args=[expense.pk]))

        for label, text in get_field_texts(expense, hidden=frozenset({"title"})):
            with self.subTest(label=label):
                self.assertContains(response, label)
                self.assertContains(response, text)
