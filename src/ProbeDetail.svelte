<script>
  import { clock, probes } from './telemetry.js';
  import { app, showProbeTrace, startProbe } from './telemetry.svelte.js';

  let probe = $derived(probes.find(item => item.id === app.probe));
  let run = $derived(app.probeRun?.kind === app.probe ? app.probeRun : null);
  let busy = $derived(Boolean(app.probeRun?.running));
</script>

{#if probe && app.capabilities.probes}
  <!-- A probe's screen (story 013, the prototype's Try It): what it does, Run, and its last run with Show Trace. -->
  <article class="ui-detail-stack detail" data-testid="probe-detail" data-probe={probe.id}>
    <section class="ui-section" aria-labelledby="probe-what">
      <h3 id="probe-what" class="ui-section-header">What It Does</h3>
      <ul class="ui-list ui-list--inset-grouped"><li class="ui-list-row">{probe.explain}</li></ul>
      <p class="ui-section-footer">{probe.footer}</p>
    </section>
    <section class="ui-section">
      <div class="ui-action-bar">
        <button id="probe-run" class="ui-action-button ui-action-button--prominent" type="button" data-testid="probe-run" disabled={busy}
          onclick={() => startProbe(probe.id)}>{run?.running ? 'Running…' : 'Run ' + probe.title}</button>
      </div>
      {#if busy && !run}
        <p class="ui-section-footer" role="status" data-testid="probe-status">Another probe is running. One runs at a time.</p>
      {:else if run?.running}
        <p class="ui-section-footer" role="status" data-testid="probe-status">The trace appears under Traces in a moment.</p>
      {:else if run?.unavailable}
        <p class="ui-section-footer ui-section-footer--error" role="status" data-testid="probe-status">{run.unavailable}</p>
      {/if}
    </section>
    {#if run?.result}
      <section class="ui-section" aria-labelledby="probe-last-run">
        <h3 id="probe-last-run" class="ui-section-header">Last Run</h3>
        <ul class="ui-list ui-list--inset-grouped" data-testid="probe-result">
          <li class="ui-list-row ui-list-row--value">
            <span class="ui-list-key">Finished</span><span class="ui-list-value"><time datetime={run.finished}>{clock(run.finished, false)}</time></span>
          </li>
          <li class="ui-list-row ui-list-row--value">
            <span class="ui-list-key">Result</span>
            <span class="ui-list-value ui-list-state" data-tone={run.failed ? 'red' : undefined} role="status">{run.result}</span>
          </li>
          <li>
            <button class="ui-list-row" type="button" data-testid="probe-show-trace" onclick={showProbeTrace}>
              <span class="ui-list-content ui-list-state" data-tone="tint">Show Trace</span>
              <ui-image-view class="ui-list-accessory ui-list-chevron" image="chevron.forward" point-size="13" symbol-weight="semibold"
                tint-color="currentColor" aria-hidden="true"></ui-image-view>
            </button>
          </li>
        </ul>
        {#if app.linkNotice}<p class="ui-section-footer ui-section-footer--error" role="status" data-testid="link-notice">{app.linkNotice}</p>{/if}
      </section>
    {/if}
  </article>
{:else}
  <div class="ui-detail-stack detail" data-testid="probe-detail">
    <!-- Without probes the list says so, and the detail stays empty, as Traces does. -->
    {#if app.capabilities.probes}
      <ui-content-unavailable-view layout="compact" heading-level="3" image="play.circle" text="Run a Probe"
        secondary-text="Its trace appears under Traces a moment after it finishes."></ui-content-unavailable-view>
    {/if}
  </div>
{/if}
