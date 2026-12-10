Feature: Filter logs by writer and severity

  Scenario: Combine writer and severity
    Given two writers recorded logs at different severities
    When I select one writer and a minimum severity
    Then only that writer's logs at or above the severity appear
    And the count shows how many records match
