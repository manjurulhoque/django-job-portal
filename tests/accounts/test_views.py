from django.test import TestCase
from django.urls import reverse
from django.utils import translation

from accounts.models import User


class BaseTest(TestCase):
    def setUp(self) -> None:
        self.language_code = translation.get_language()
        self.user = User.objects.create_user(password="Abcdefgh.1", email="test@test.com")


class TestLoginView(BaseTest):
    def setUp(self) -> None:
        super(TestLoginView, self).setUp()
        self.response = self.client.get(reverse("accounts:login"))

    def test_csrf(self):
        self.assertTemplateUsed(self.response, "accounts/login.html")
        self.assertContains(self.response, "csrfmiddlewaretoken")

    def test_redirect_if_authenticated(self):
        self.client.login(email="test@test.com", password="Abcdefgh.1")
        response = self.client.get(reverse("accounts:login"))
        self.assertURLEqual(reverse("jobs:home"), "/" + self.language_code + response.url)
        self.client.logout()

    def test_submit_form(self):
        response = self.client.post(reverse("accounts:login"), {"email": "test@test.com", "password": "Abcdefgh.1"})
        self.assertURLEqual(reverse("jobs:home"), "/" + self.language_code + response.url)

    def test_invalid_credentials_show_generic_message(self):
        # Same professional message for a wrong password, an unknown email,
        # and both being wrong -- never revealing which part was incorrect.
        for credentials in (
            {"email": "test@test.com", "password": "wrong-password"},
            {"email": "nobody@test.com", "password": "Abcdefgh.1"},
            {"email": "nobody@test.com", "password": "wrong-password"},
        ):
            response = self.client.post(reverse("accounts:login"), credentials)
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Invalid email or password. Please check your details and try again.")
            # The entered email stays filled in so only the password needs fixing,
            # while the submitted password is never echoed back into the page.
            self.assertContains(response, f'value="{credentials["email"]}"')
            self.assertNotContains(response, f'value="{credentials["password"]}"')
            self.assertNotContains(response, "User Does Not Exist")
            self.assertNotContains(response, "Password Does not Match")


class TestRegisterViewsPreserveInputOnError(BaseTest):
    def test_employee_register_preserves_non_password_fields_on_error(self):
        response = self.client.post(
            reverse("accounts:employee-register"),
            {
                "first_name": "Jane",
                "last_name": "Doe",
                "email": "jane@example.com",
                "gender": "female",
                "password1": "Pass12345",
                "password2": "mismatch123",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="Jane"')
        self.assertContains(response, 'value="Doe"')
        self.assertContains(response, 'value="jane@example.com"')
        self.assertContains(response, "checked")
        self.assertNotContains(response, 'value="Pass12345"')
        self.assertNotContains(response, 'value="mismatch123"')

    def test_employer_register_preserves_non_password_fields_on_error(self):
        response = self.client.post(
            reverse("accounts:employer-register"),
            {
                "first_name": "Acme Ltd",
                "last_name": "123 Street",
                "email": "hr@acme.example.com",
                "password1": "Pass12345",
                "password2": "mismatch123",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="Acme Ltd"')
        self.assertContains(response, 'value="123 Street"')
        self.assertContains(response, 'value="hr@acme.example.com"')
        self.assertNotContains(response, 'value="Pass12345"')
        self.assertNotContains(response, 'value="mismatch123"')


class TestLogoutView(BaseTest):
    def setUp(self) -> None:
        super(TestLogoutView, self).setUp()
        self.client.login(email="test@test.com", password="Abcdefgh.1")

    def test_redirect_after_logout(self):
        response = self.client.get(reverse("accounts:logout"))
        self.assertEqual(response.status_code, 302)
        self.assertURLEqual(reverse("accounts:login"), "/" + self.language_code + response.url + "/")
