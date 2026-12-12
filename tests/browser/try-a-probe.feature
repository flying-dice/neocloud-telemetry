Feature: Try a sample probe on a provider that runs probes

  The approved card's Try It row opens the sample probes of story 013 (NEOC-613). They are proved against a capable
  fixture that runs probes and records their traces; the qualified node says probes are unavailable.

  Scenario: Run one probe at a time and open its trace
    Given the provider reports trace reads and probes
    When I open Try It
    Then Probe, Failing Probe and Render Error are listed
    When I run Probe and choose Failing Probe while it runs
    Then Run Failing Probe is unavailable and says another probe is running
    When Probe finishes
    Then its last run says "Answered: 3 units" with Show Trace
    When I choose Show Trace
    Then Traces opens the probe's trace, which is listed

  Scenario: A failing probe says so
    When I run Failing Probe
    Then its result says "The probe failed on purpose" in red

  Scenario: Render Error asks first
    When I run Render Error
    Then an alert says the page will fail on purpose and how to recover
    When I choose Cancel
    Then no probe runs and Run Render Error has focus
    When I run it again and choose Run Probe
    Then the probe runs and the page fails to draw on purpose

  Scenario: The qualified node has no probes
    Given the provider reports neither trace reads nor probes
    When I open Try It
    Then Probes Unavailable appears with no Run control, and nothing is posted
