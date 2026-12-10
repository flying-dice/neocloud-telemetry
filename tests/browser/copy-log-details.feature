Feature: Copy log details for a report

  Scenario: Copy via a named action
    Given a log is open
    When I activate Copy Details by keyboard or touch
    Then one JSON document contains the selected log
    And the app announces that it was copied

  Scenario: Show clipboard refusal
    Given a log is open and the clipboard refuses writes
    When I activate Copy Details
    Then the app announces that copying failed
