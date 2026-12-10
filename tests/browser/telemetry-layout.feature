Feature: Read Telemetry on desktop, tablet and phone

  Scenario: Use named controls at all three widths in light and dark
    Given Telemetry is opened at its slashless installed mount
    When I navigate to Logs, open a record and return to the list
    Then only packaged resources and approved reads were requested
    And named controls are in the keyboard order and inactive views are excluded
    And touch controls are at least 44 pixels high
    And the list and detail fit the viewport
