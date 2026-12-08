"""
Models for Customer

All models are stored in this module.
"""

import logging
import re

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func

logger = logging.getLogger("flask.app")

# Create the SQLAlchemy object to be initialized later in init_db()
db = SQLAlchemy()


class DataValidationError(Exception):
    """Used for data validation errors when deserializing."""


# A dot-atom local part, then domain labels that start and end with a letter
# or digit, then a top-level domain of at least two letters
EMAIL_PATTERN = re.compile(
    r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*"
    r"@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}"
)

# The longest value each text column accepts
MAX_LENGTHS = {"first_name": 64, "last_name": 64, "email": 254, "address": 256}


def required_text(data, field_name):
    """Returns a required text field without surrounding whitespace"""
    value = data[field_name]
    if not isinstance(value, str):
        raise DataValidationError(f"Invalid customer: {field_name} must be a string")
    value = value.strip()
    if not value:
        raise DataValidationError(f"Invalid customer: {field_name} is required")
    return value


def check_lengths(values):
    """Rejects text values that are longer than their database columns"""
    for field_name, limit in MAX_LENGTHS.items():
        if values[field_name] is not None and len(values[field_name]) > limit:
            raise DataValidationError(
                f"Invalid customer: {field_name} must be at most {limit} characters"
            )


class Customer(db.Model):
    """Class that represents a customer."""

    ##################################################
    # Table Schema
    ##################################################
    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(64), nullable=False)
    last_name = db.Column(db.String(64), nullable=False)
    email = db.Column(db.String(256), nullable=False)
    address = db.Column(db.String(256), nullable=True)
    active = db.Column(db.Boolean, nullable=False, default=True)

    def __repr__(self):
        return f"<Customer {self.email} id=[{self.id}]>"

    def create(self):
        """Creates a customer in the database."""
        logger.info("Creating customer %s", self.email)
        self.id = None  # pylint: disable=invalid-name

        try:
            db.session.add(self)
            db.session.commit()
        except Exception as error:
            db.session.rollback()
            logger.error("Error creating customer: %s: %s", self, error)
            raise DataValidationError(
                "Unable to create the customer with the data provided"
            ) from error

    def update(self):
        """Updates a customer in the database."""
        logger.info("Updating customer %s", self.email)

        try:
            db.session.commit()
        except Exception as error:
            db.session.rollback()
            logger.error("Error updating customer: %s: %s", self, error)
            raise DataValidationError(
                "Unable to update the customer with the data provided"
            ) from error

    def delete(self):
        """Removes a customer from the database."""
        logger.info("Deleting customer %s", self.email)

        try:
            db.session.delete(self)
            db.session.commit()
        except Exception as error:
            db.session.rollback()
            logger.error("Error deleting customer: %s: %s", self, error)
            raise DataValidationError(
                "Unable to delete the customer with the data provided"
            ) from error

    def serialize(self):
        """Serializes a customer into a dictionary."""
        return {
            "id": self.id,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "email": self.email,
            "address": self.address,
            "active": self.active,
        }

    def deserialize(self, data):
        """
        Deserializes a customer from a dictionary.

        Args:
            data (dict): A dictionary containing customer attributes.

        Returns:
            Customer: The deserialized customer.

        Raises:
            DataValidationError: If required fields or values are invalid.
        """
        try:
            values = {
                field_name: required_text(data, field_name)
                for field_name in ("first_name", "last_name", "email")
            }

            values["email"] = values["email"].lower()
            if not EMAIL_PATTERN.fullmatch(values["email"]):
                raise DataValidationError(
                    "Invalid customer: email is not a valid email address"
                )

            address = data.get("address")
            if address is not None and not isinstance(address, str):
                raise DataValidationError(
                    "Invalid customer: address must be a string or None"
                )
            values["address"] = (address.strip() or None) if address else None

            active = data.get("active", True)
            if not isinstance(active, bool):
                raise DataValidationError("Invalid customer: active must be a boolean")

        except KeyError as error:
            raise DataValidationError(
                "Invalid customer: missing " + error.args[0]
            ) from error
        except TypeError as error:
            raise DataValidationError(
                "Invalid customer: request body contained bad or no data " + str(error)
            ) from error

        check_lengths(values)

        self.first_name = values["first_name"]
        self.last_name = values["last_name"]
        self.email = values["email"]
        self.address = values["address"]
        self.active = active
        return self

    ##################################################
    # CLASS METHODS
    ##################################################

    @classmethod
    def all(cls):
        """Returns all customers in the database."""
        logger.info("Processing all customers")
        return cls.query.all()

    @classmethod
    def find(cls, customer_id):
        """Finds a customer by its ID."""
        logger.info("Processing lookup for customer ID %s", customer_id)
        return cls.query.get(customer_id)

    @classmethod
    def find_by_email(cls, email):
        """Returns customers matching the given email address in any letter case."""
        logger.info("Processing customer query for email %s", email)
        return cls.query.filter(func.lower(cls.email) == email.strip().lower())

    @classmethod
    def email_taken(cls, email, customer_id=None):
        """Returns True if a customer other than customer_id uses the email."""
        with db.session.no_autoflush:
            query = cls.find_by_email(email)
            if customer_id is not None:
                query = query.filter(cls.id != customer_id)
            return query.first() is not None

    @classmethod
    def find_by_attributes(cls, filters):
        """Returns customers that match every given attribute.

        Args:
            filters (dict): attribute names (first_name, last_name, email,
                active) mapped to the values to match.
        """
        logger.info("Processing customer query for %s", filters)
        query = cls.query
        for name, value in filters.items():
            if name == "email":
                query = query.filter(func.lower(cls.email) == value.strip().lower())
            else:
                query = query.filter(getattr(cls, name) == value)
        return query

    @classmethod
    def find_by_first_name(cls, first_name):
        """Returns customers matching the given first name."""
        logger.info("Processing customer query for first name %s", first_name)
        return cls.query.filter(cls.first_name == first_name)

    @classmethod
    def find_by_last_name(cls, last_name):
        """Returns customers matching the given last name."""
        logger.info("Processing customer query for last name %s", last_name)
        return cls.query.filter(cls.last_name == last_name)

    @classmethod
    def find_by_active(cls, active):
        """Returns customers matching the given active status."""
        logger.info("Processing customer query for active status %s", active)
        return cls.query.filter(cls.active == active)
