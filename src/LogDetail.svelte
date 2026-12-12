<script>
  import { logTime, longTime, severityTone, titleCase } from './telemetry.js';
  import { app, currentLog, logGone, showTrace } from './telemetry.svelte.js';

  let line = $derived(currentLog());
  let facts = $derived(line ? [
    ['Written By', line.app], ['Node', line.node], ['Revision', line.revision], ['Log ID', String(line.id)],
    ...(app.capabilities.traces && line.trace ? [['Trace', line.trace], ['Span', line.span ?? 'None']] : []),
  ] : []);
</script>

{#if line}
  <article class="ui-detail-stack detail" data-testid="log-detail" data-level={line.level}>
    <header class="ui-inspector-header ui-inspector-header--stacked">
      <h3 class="ui-inspector-header-title ui-list-state" data-tone={severityTone[line.level]}>{titleCase(line.level)}</h3>
      <p class="ui-mono-value message">{line.message}</p>
      <time class="ui-list-secondary" datetime={logTime(line)}>{longTime(logTime(line))}</time>
    </header>
    <ul class="ui-list ui-list--inset-grouped" aria-label="Details">
      {#each facts as [key, value] (key)}
        <li class="ui-list-row ui-list-row--value">
          <span class="ui-list-key">{key}</span><span class="ui-list-value ui-list-value--mono">{value}</span>
        </li>
      {/each}
    </ul>
    {#if app.capabilities.traces}
      <!-- Jump from a log to its trace (story 011), offered by a provider with trace reads. -->
      <section class="ui-section">
        {#if line.trace}
          <div><button class="ui-action-button ui-action-button--prominent" type="button" data-testid="show-trace" onclick={() => showTrace(line)}>
            <ui-image-view image="point.3.connected.trianglepath.dotted" point-size="15" tint-color="currentColor" aria-hidden="true"></ui-image-view>
            Show Trace</button></div>
          {#if app.linkNotice}<p class="ui-section-footer ui-section-footer--error" role="status" data-testid="link-notice">{app.linkNotice}</p>{/if}
        {:else}
          <p class="ui-section-footer" data-testid="no-trace">This log was written outside any call, so it has no trace.</p>
        {/if}
      </section>
    {/if}
  </article>
{:else}
  <div class="ui-detail-stack detail" data-testid="log-detail">
    <ui-content-unavailable-view layout="compact" heading-level="3" image={logGone() ? 'clock.arrow.circlepath' : 'text.alignleft'}
      text={logGone() ? 'Log Unavailable' : 'Select a Log'}
      secondary-text={logGone() ? 'This log is no longer available.' : 'Choose a log to read its details.'}></ui-content-unavailable-view>
  </div>
{/if}
