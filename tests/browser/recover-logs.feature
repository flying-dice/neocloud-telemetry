Feature: Recover when logs cannot be read

  Scenario: Retry a failed first read or a stale reading
    Given the node cannot return the app index on first read
    Then Telemetry explains that logs are unavailable and offers Retry
    When Retry succeeds and a later writer request fails
    Then the last reading remains with a stale notice and Retry
    And retrying after recovery updates the reading

  Scenario: Remove one revoked writer's data
    Given a log is open and another writer also has records
    When the app log request for the open writer returns 403
    Then rows from that writer and its open detail disappear
    And its copy action is removed while authorized writers remain readable

  Scenario: Remove all data when the operator session is revoked
    Given a log is open
    When the app index returns 401
    Then no previous rows, detail, or copy action remain
    And the app describes the loss of access

  Scenario: Show progress while the first operator read is pending
    Given the installed app has loaded its own bundled assets
    When the first writer response is slow
    Then the app shows a reading state before reporting results

  Scenario: Distinguish partial failure from an empty system
    Given one writer returned no records and another writer did not respond
    Then the app names the unreadable writer and offers Retry
    And the app does not say that the node returned no records
