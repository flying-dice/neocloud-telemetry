Feature: Browse logs and see which Telemetry views the node supports

  Scenario: Read the installed app and the operator's log endpoints
    Given the sealed app is installed on the published CLI
    When the operator reads the app health, app index and a writer's logs
    Then health reports traces unavailable and the log response contains real node records
    And Telemetry explains that traces and probes are unavailable
    And Telemetry only requests approved read endpoints

  Scenario: Compare logs from two writers which reuse an identifier
    Given two writers recorded the same identifier at different epoch times
    When I open Logs and choose either entry
    Then the messages appear newest first with writer, severity and time
    And each entry opens its own details

  Scenario: View a bounded list of logs
    Given the combined writers have more than 300 loaded records
    When I open Logs
    Then only the newest 300 rows appear and the list shows that it is limited

  Scenario: Read an empty log list
    Given every authorized writer has returned no records
    When I open Logs
    Then No Logs appears
