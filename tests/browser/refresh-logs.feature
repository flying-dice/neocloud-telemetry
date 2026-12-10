Feature: Stay current while reading logs

  Scenario: Add a new log without moving my selection
    Given I have narrowed the list and opened a log
    When another log from the same writer arrives
    Then the next read sends that writer's last cursor
    And the matching list updates while my detail and filters stay in place

  Scenario: Pause refresh and avoid overlapping reads
    Given a read is still in flight when a refresh is due
    When the window remains visible and I request another read
    Then only one read round is active
    When the window becomes hidden
    Then there are no scheduled reads until it becomes visible again

  Scenario: Explain an open record leaving the reading window
    Given one of the oldest records in a full window is open
    When new entries push it out of the retained window
    Then the detail says the record is unavailable and cannot be copied
