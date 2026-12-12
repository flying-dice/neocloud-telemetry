Feature: Read a trace on a provider with bounded trace reads

  The approved card's Trace route depends on bounded trace reads (NEOC-617). It is proved against a capable fixture
  serving the card's traces; the qualified node keeps its Traces Unavailable state.

  Scenario: Read the card's failed trace
    Given the provider reports trace reads and has recorded four traces
    When I open Telemetry
    Then Traces lists notes.search, todos.list, notes.list and calculator.evaluate newest first
    And notes.search says 1 failed
    When I open notes.search
    Then its app, duration, span count, start time and trace ID appear
    And the failure card says "Something in this trace failed." and "query_index timed out."
    And the timeline lists four steps by depth with their layers, durations and bars on the trace's own scale
    And Trace Logs lists "Search index did not respond in time."

  Scenario: Open and close a step's or a log's details
    Given notes.search is open
    When I choose query_index
    Then its layer, status, start, duration, span ID and attributes appear under it
    When I choose it again
    Then its details close
    When I choose its trace log
    Then the log names its step and query_index is marked in the timeline
    And Copy Details copies every span in timeline order with its depth, then the logs

  Scenario: Narrow traces by Failed and search
    Given the provider has recorded four traces
    When I show only failed traces and search for another call
    Then No Matching Traces appears
    And the count says how many of the traces match
    When I switch to Logs and back
    Then the search is cleared and Failed stays on

  Scenario: Jump from a log to its trace
    Given a log written inside a call and one written outside any call
    When I open the log written outside any call
    Then it says it has no trace
    When I open the other log and choose Show Trace
    Then Traces opens its trace with the log's step marked
    When the host no longer keeps the trace and I choose Show Trace again
    Then the log says the trace is no longer kept and stays open
