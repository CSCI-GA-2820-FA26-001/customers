"""Behave hooks for browser-based CustomerHub tests."""

import json
import os
from urllib import request

from selenium import webdriver
from selenium.webdriver.chrome.service import Service


def before_all(context):
    """Initialize shared BDD configuration."""
    context.bdd_environment_ready = True
    context.base_url = os.getenv(
        "BASE_URL",
        "http://127.0.0.1:8080",
    )


def _customer_ids(context):
    """Return the ids of the customers that exist now, or None if unknown."""
    url = f"{context.base_url.rstrip('/')}/api/customers"
    try:
        with request.urlopen(url, timeout=10) as response:
            return {customer["id"] for customer in json.load(response)}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _delete_customer(context, customer_id):
    """Delete one customer that a scenario created."""
    url = f"{context.base_url.rstrip('/')}/api/customers/{customer_id}"
    req = request.Request(url, method="DELETE")
    with request.urlopen(req, timeout=10) as response:
        if response.status not in (200, 202, 204):
            raise AssertionError(f"Unexpected cleanup status: {response.status}")


def before_scenario(context, scenario):
    """Initialize a browser for each scenario."""
    context.test_customer_id = None
    context.driver = None
    assert context.bdd_environment_ready is True
    # Remember which customers existed, so cleanup removes only new ones
    context.existing_customer_ids = _customer_ids(context)
    if scenario.feature.filename.endswith("deployed_service.feature"):
        return

    options = webdriver.ChromeOptions()
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1440,1000")
    chrome_binary = os.getenv("CHROME_BINARY")
    chromedriver_path = os.getenv("CHROMEDRIVER_PATH")

    if chrome_binary:
        options.binary_location = chrome_binary

    if chromedriver_path:
        context.driver = webdriver.Chrome(
            service=Service(chromedriver_path),
            options=options,
        )
    else:
        context.driver = webdriver.Chrome(options=options)
    context.driver.implicitly_wait(3)


def after_scenario(context, scenario):
    """Close the browser and delete every customer the scenario created.

    Customers that existed before the scenario are never touched.
    """
    driver = getattr(context, "driver", None)

    if driver is not None:
        driver.quit()
        context.driver = None

    created = set()
    before = getattr(context, "existing_customer_ids", None)
    if before is not None:
        after = _customer_ids(context)
        if after is not None:
            created = after - before

    customer_id = getattr(context, "test_customer_id", None)
    if customer_id is not None:
        created.add(customer_id)

    try:
        for new_id in sorted(created):
            _delete_customer(context, new_id)
    finally:
        context.test_customer_id = None
        context.existing_customer_ids = None
