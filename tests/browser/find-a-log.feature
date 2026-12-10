Feature: Find a log

  Scenario: Search within the chosen writer and severity
    Given I have narrowed the list by writer and severity
    When I enter part of a message or writer name with another letter case
    Then only matching logs in the narrowed list appear
    When I enter text with no matches
    Then No Matching Logs appears
