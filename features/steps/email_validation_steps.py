"""Step definitions for email address validation in the Create Customer UI.

The browser is the only interface under test. No REST calls and no database
access are used.
"""

import uuid

from behave import given, then, when
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

TIMEOUT = 10


def _unique(prefix):
    """Return a value that does not collide with existing customers."""
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def _type(context, element_id, value):
    """Type a value into a form field."""
    element = context.driver.find_element(By.ID, element_id)
    element.clear()
    element.send_keys(value)


def _fill(context, email):
    """Fill the required fields with unique names and the given email."""
    context.first_name = _unique("Email")
    context.last_name = _unique("Check")
    context.email = email
    _type(context, "field-first-name", context.first_name)
    _type(context, "field-last-name", context.last_name)
    _type(context, "field-email", context.email)
    context.rows_before_submit = len(
        context.driver.find_elements(By.CSS_SELECTOR, "#customers tbody tr")
    )


@when('I enter a new customer with the email "{email}"')
def step_enter_email(context, email):
    """Fill the form with the given email address."""
    _fill(context, email)


@when("I enter a new customer with a tagged email address")
def step_enter_tagged_email(context):
    """Fill the form with a valid email address that contains a plus sign."""
    _fill(context, f"{_unique('email').lower()}+demo@example.com")


def _wait_for_status(context, text):
    """Wait until the form status message contains the given text."""

    def _ready(driver):
        status = driver.find_element(By.ID, "form-status")
        return text in status.text.lower() and status.text

    return WebDriverWait(context.driver, TIMEOUT).until(_ready)


@given("a customer with a unique email address was created through the form")
def step_create_unique_customer(context):
    """Create a customer through the form and remember its email."""
    _fill(context, f"{_unique('dup').lower()}@example.com")
    context.driver.find_element(By.ID, "save-customer").click()
    _wait_for_status(context, "created")
    context.used_email = context.email


@when("I enter a new customer with the same email address")
def step_enter_same_email(context):
    """Fill the form with the email of the customer created before."""
    _fill(context, context.used_email.upper())


@then("the UI says that the email address is already in use")
def step_email_in_use(context):
    """Verify the form explains that the email is already used."""
    _wait_for_status(context, "already exists")
