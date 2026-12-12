<script>
  import LogDetail from './LogDetail.svelte';
  import ProbeDetail from './ProbeDetail.svelte';
  import TraceDetail from './TraceDetail.svelte';
  import { probeTitle } from './telemetry.js';
  import { app, back, copyDetails, currentLog } from './telemetry.svelte.js';

  let traces = $derived(app.view === 'traces');
  let tryIt = $derived(app.view === 'probes');
  let canCopy = $derived(traces ? Boolean(app.detail && app.trace) : !tryIt && Boolean(currentLog()));
  let title = $derived(traces ? 'Trace' : tryIt ? (app.probe ? probeTitle(app.probe) : 'Try It') : 'Log');
  let backTo = $derived(traces ? 'Traces' : tryIt ? 'Try It' : 'Logs');
</script>

<section id="detail-pane" class="ui-workspace-detail ui-workspace-detail--plain ui-workspace-pane" data-testid="detail-pane"
  aria-labelledby="detail-title" inert={app.navOpen}>
  <header class="ui-title-bar ui-title-bar--centered">
    <button id="detail-back" class="ui-toolbar-icon ui-toolbar-icon--glass ui-workspace-detail-back" type="button"
      aria-label={'Back to ' + backTo} data-testid="detail-back" onclick={back}>
      <ui-image-view image="chevron.backward" point-size="19" symbol-weight="medium" aria-hidden="true"></ui-image-view>
    </button>
    <h2 id="detail-title" class="ui-title-bar-title" tabindex="-1">{title}</h2>
    <div class="ui-title-bar-actions">
      {#if canCopy}
        <button id="copy-details" class="ui-toolbar-icon ui-toolbar-icon--glass" type="button" aria-label="Copy Details"
          data-testid="copy-details" onclick={copyDetails}>
          <ui-image-view image="doc.on.doc" point-size="19" aria-hidden="true"></ui-image-view>
        </button>
      {/if}
    </div>
  </header>
  <div id="detail-scroll" class="ui-workspace-scroll">
    {#if app.copy && !app.copy.ok}
      <div class="ui-callout notice" data-tone="red">
        <p role="status" data-testid="copy-status">The clipboard did not take it: this window may not write to it.</p>
        <div><button id="copy-retry" class="ui-action-button ui-action-button--danger" type="button" data-testid="copy-retry"
          onclick={copyDetails}>Try Again</button></div>
      </div>
    {/if}
    {#if traces}
      <TraceDetail />
    {:else if tryIt}
      <ProbeDetail />
    {:else}
      <LogDetail />
    {/if}
  </div>
</section>
