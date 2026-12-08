Feature: Email address validation
  As an admin of the Customers service
  I need the UI to reject malformed email addresses
  So that only usable contact details are saved

  Scenario Outline: Reject a malformed email address
    Given I am on the Customers admin page
    When I enter a new customer with the email "<email>"
    And I submit the form
    Then the customer is not created
    And the UI identifies that the email address is invalid

    Examples:
      | email            |
      | acme..gmail.com  |
      | acme@..gmail.com |
      | acme@gmail..com  |
      | a@b              |
      | .ada@example.com |

  Scenario: Accept an email address with a plus sign
    Given I am on the Customers admin page
    When I enter a new customer with a tagged email address
    And I submit the form
    Then the customer is created successfully
    And the new customer appears in the UI
    And the customer's saved details are displayed correctly

  Scenario: Reject an email address another customer already uses
    Given I am on the Customers admin page
    And a customer with a unique email address was created through the form
    When I enter a new customer with the same email address
    And I submit the form
    Then the customer is not created
    And the UI says that the email address is already in use
