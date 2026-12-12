<script>
  import { UIButtonConfiguration } from '../node_modules/uikit-lit/dist/components/atoms/button.js';
  import { levels, logKey } from './operator-logs.js';
  import { traceLimit } from './operator-traces.js';
  import { clock, duration, logTime, longTime, plural, probes, severityTone, titleCase, tracesCount } from './telemetry.js';
  import {
    app, chooseLog, chooseProbe, chooseTrace, refresh, setLogFilter, setNavigation, setTraceQuery, toggleFailed, toggleSearch, traceFiltering,
    visibleLogs, visibleTraces,
  } from './telemetry.svelte.js';

  let logs = $derived(visibleLogs());
  let traces = $derived(visibleTraces());
  let incomplete = $derived(Boolean(app.failure || app.unavailable.length));
  let readFailure = $derived(app.failure || (app.unavailable.length ? 'Could not read logs from ' + app.unavailable.join(', ') + '.' : ''));
  let firstReadFailed = $derived(Boolean(readFailure && !app.records.length && !app.ready));
  let bounded = $derived(app.truncated && app.records.length === 300);
  let count = $derived(bounded ? logs.length + ' of 300+ Logs'
    : (logs.length === app.records.length ? '' : logs.length + ' of ') + app.records.length + ' Logs');
  let title = $derived({ traces: 'Traces', logs: 'Logs', probes: 'Try It' }[app.view] ?? 'Telemetry');
  const shownLevels = levels.filter(level => level !== 'trace');
</script>

<section id="logs-pane" class="ui-workspace-list ui-workspace-list--plain ui-workspace-pane ui-workspace-pane--plain" data-testid="logs-pane"
  aria-labelledby="list-title" inert={app.navOpen}>
  <header class="ui-title-bar ui-title-bar--centered">
    <button id="sidebar-toggle" class="ui-toolbar-icon ui-toolbar-icon--glass ui-workspace-toggle" type="button" aria-label="Show sidebar"
      aria-controls="sidebar" aria-expanded={app.navOpen} data-testid="sidebar-toggle" onclick={() => setNavigation(true)}>
      <ui-image-view image={app.compact ? 'chevron.backward' : 'sidebar.left'} point-size="19" symbol-weight="medium" aria-hidden="true"></ui-image-view>
    </button>
    <h1 id="list-title" class="ui-title-bar-title" tabindex="-1">{title}</h1>
    <div class="ui-title-bar-actions">
      {#if app.view === 'logs'}
        <button id="refresh" class="ui-toolbar-icon ui-toolbar-icon--glass" type="button" aria-label="Refresh logs" data-testid="refresh"
          onclick={refresh}>
          <ui-image-view image="arrow.clockwise" point-size="19" symbol-weight="medium" aria-hidden="true"></ui-image-view>
        </button>
      {:else if app.view === 'traces' && app.capabilities.traces}
        <button class="ui-toolbar-icon ui-toolbar-icon--glass" type="button" aria-label="Show Only Failed Traces" aria-pressed={app.failedOnly}
          data-testid="failed-filter" onclick={toggleFailed}>
          <ui-image-view image={app.failedOnly ? 'line.3.horizontal.decrease.circle.fill' : 'line.3.horizontal.decrease'} point-size="19"
            symbol-weight="medium" aria-hidden="true"></ui-image-view>
        </button>
        <button class="ui-toolbar-icon ui-toolbar-icon--glass" type="button" aria-label="Search Traces" aria-expanded={app.searchOpen}
          aria-controls="trace-search" data-testid="trace-search-toggle" onclick={toggleSearch}>
          <ui-image-view image="magnifyingglass" point-size="19" symbol-weight="medium" tint-color="var(--fleet-label)" aria-hidden="true"></ui-image-view>
        </button>
      {/if}
    </div>
  </header>

  <div class="ui-workspace-scroll" id="list-scroll">
    {#if app.view === 'logs'}
      <div class="ui-list-header">
        <ui-search-text-field id="log-search" data-testid="log-search" appearance="grouped" placeholder="Find a log"
          accessibility-label="Find a log" clear-button-mode="whileEditing" text={app.query}
          oneditingChanged={event => setLogFilter('query', event.detail.text)}></ui-search-text-field>
        <ul class="ui-list ui-list--inset-grouped" aria-label="Filters">
          <li class="ui-list-row ui-list-row--value">
            <label class="ui-list-key" for="severity-filter">Show</label>
            <span class="ui-list-picker">
              <select id="severity-filter" data-testid="severity-filter" value={app.minimum}
                onchange={event => setLogFilter('minimum', event.currentTarget.value)}>
                {#each shownLevels as level (level)}<option value={level}>{titleCase(level)}</option>{/each}
              </select>
            </span>
          </li>
          <li class="ui-list-row ui-list-row--value">
            <label class="ui-list-key" for="writer-filter">Written By</label>
            <span class="ui-list-picker">
              <select id="writer-filter" data-testid="writer-filter" value={app.writer}
                onchange={event => setLogFilter('writer', event.currentTarget.value)}>
                <option value="">All</option>
                {#each app.writers as writer (writer)}<option value={writer}>{writer}</option>{/each}
              </select>
            </span>
          </li>
        </ul>
      </div>
      {#if readFailure}
        <div class="ui-callout notice" data-tone="red">
          <p role="status" data-testid="read-status">
            {#if firstReadFailed}
              <strong class="ui-callout-title">
                <ui-image-view image="exclamationmark.circle.fill" point-size="17" tint-color="currentColor" aria-hidden="true"></ui-image-view>
                Telemetry Unavailable.
              </strong>
            {/if}
            <span>{readFailure}</span>
          </p>
          <div><button class="ui-action-button ui-action-button--danger" type="button" data-testid="retry" onclick={refresh}>
            {firstReadFailed ? 'Try Again' : 'Retry'}</button></div>
        </div>
      {/if}
      {#if !(!app.records.length && (!app.ready || incomplete))}
        <h2 id="logs-count" class="ui-list-header-summary count" data-testid="logs-count">{count}</h2>
      {/if}
      {#if logs.length}
        <ul id="log-list" class="ui-list ui-list--grouped-media rows" aria-label="Log records">
          {#each logs as line (logKey(line))}
            {@const key = logKey(line)}
            <li>
              <button id={'log-' + key.replace(':', '-')} class="ui-list-row ui-list-row--media" type="button" data-testid="log-row"
                data-log-id={line.id} data-writer={line.app} data-level={line.level}
                aria-current={!app.compact && key === app.selection ? 'true' : undefined} onclick={() => chooseLog(line)}>
                <span class="ui-list-content">
                  <span class="ui-list-subtitle ui-mono-value call">{line.message}</span>
                  <span class="line ui-list-secondary">
                    <span><span class="ui-list-state" data-tone={severityTone[line.level]}>{titleCase(line.level)}</span> · {line.app}</span>
                    <time class="trailing" datetime={logTime(line)} title={longTime(logTime(line))}>{clock(logTime(line))}</time>
                  </span>
                </span>
                <ui-image-view class="ui-list-accessory ui-list-chevron ui-workspace-compact-accessory" image="chevron.forward"
                  point-size="13" symbol-weight="semibold" tint-color="currentColor" aria-hidden="true"></ui-image-view>
              </button>
            </li>
          {/each}
        </ul>
      {:else if app.records.length}
        <ui-content-unavailable-view layout="compact" heading-level="2" image="magnifyingglass" role="status" text="No Matching Logs"
          secondary-text={'Show ' + titleCase(app.minimum) + ' and above, written by ' + (app.writer || 'all apps')
            + (app.query.trim() ? ', matching “' + app.query.trim() + '”' : '') + '.'}></ui-content-unavailable-view>
      {:else if app.ready && !incomplete}
        <ui-content-unavailable-view layout="compact" heading-level="2" image="text.alignleft" role="status" text="No Logs"
          secondary-text="The node returned no records from its apps."></ui-content-unavailable-view>
      {:else if !incomplete || app.loading}
        <ui-content-unavailable-view layout="compact" heading-level="2" configuration="loading" role="status"
          text="Reading what was recorded"></ui-content-unavailable-view>
      {/if}

    {:else if app.view === 'traces' && !app.capabilities.traces}
      <ui-content-unavailable-view layout="compact" heading-level="2" image="point.3.connected.trianglepath.dotted" data-testid="traces-unavailable"
        text="Traces Unavailable" secondary-text="This node provides application logs."></ui-content-unavailable-view>

    {:else if app.view === 'traces'}
      {#if app.searchOpen || app.traceQuery}
        <div class="ui-list-header">
          <ui-search-text-field id="trace-search" data-testid="trace-search" appearance="grouped"
            placeholder="Search by call or app" accessibility-label="Search traces" clear-button-mode="whileEditing" text={app.traceQuery}
            oneditingChanged={event => setTraceQuery(event.detail.text)}></ui-search-text-field>
        </div>
      {/if}
      {#if app.traceFailure}
        <div class="ui-callout notice" data-tone="red">
          <p role="status" data-testid="traces-status">
            {#if !app.traces?.length}
              <strong class="ui-callout-title">
                <ui-image-view image="exclamationmark.circle.fill" point-size="17" tint-color="currentColor" aria-hidden="true"></ui-image-view>
                Telemetry Unavailable.
              </strong>
            {/if}
            <span>{app.traceFailure}</span>
          </p>
          <div><button class="ui-action-button ui-action-button--danger" type="button" data-testid="traces-retry" onclick={refresh}>
            {app.traces?.length ? 'Retry' : 'Try Again'}</button></div>
        </div>
      {/if}
      {#if app.traces?.length && traceFiltering()}
        <h2 class="ui-list-header-summary count" data-testid="traces-count">{tracesCount(traces.length, app.traceTotal, true)}</h2>
      {/if}
      {#if traces.length}
        <ul class="ui-list ui-list--grouped-media rows" aria-label="Traces" data-testid="trace-list">
          {#each traces as trace (trace.trace)}
            <li>
              <button id={'trace-' + trace.trace} class="ui-list-row ui-list-row--media" type="button" data-testid="trace-row"
                data-trace={trace.trace} aria-current={!app.compact && trace.trace === app.trace ? 'true' : undefined}
                onclick={() => chooseTrace(trace.trace)}>
                <span class="ui-list-content">
                  <span class="ui-list-title ui-mono-value call">{trace.call}</span>
                  <span class="line ui-list-secondary"><span>{trace.app}</span><span class="trailing">{duration(trace.durationMs)}</span></span>
                  <span class="ui-list-footnote ui-list-secondary">
                    <span>{clock(trace.started, false)} · {plural(trace.spanCount, 'span')}</span>
                    {#if trace.failed}
                      <span class="ui-list-state failures" data-tone="red">
                        <ui-image-view image="exclamationmark.circle.fill" point-size="18" tint-color="currentColor" aria-hidden="true"></ui-image-view>
                        <span>{trace.failed} failed</span>
                      </span>
                    {/if}
                  </span>
                </span>
                <ui-image-view class="ui-list-accessory ui-list-chevron ui-workspace-compact-accessory" image="chevron.forward"
                  point-size="13" symbol-weight="semibold" tint-color="currentColor" aria-hidden="true"></ui-image-view>
              </button>
            </li>
          {/each}
        </ul>
        {#if app.tracesTruncated}
          <p class="ui-list-header-summary count" data-testid="traces-footer">Showing the newest {traceLimit} of {app.traceTotal}.</p>
        {/if}
      {:else if app.traces?.length}
        <ui-content-unavailable-view layout="compact" heading-level="2" image="magnifyingglass" role="status" text="No Matching Traces"
          secondary-text={app.traceQuery.trim()
            ? 'No' + (app.failedOnly ? ' failed' : '') + ' trace matches “' + app.traceQuery.trim() + '”.'
            : 'No recorded trace has a failure.'}></ui-content-unavailable-view>
      {:else if app.traces}
        <ui-content-unavailable-view layout="compact" heading-level="2" image="point.3.connected.trianglepath.dotted" role="status"
          text="No Traces Yet" secondary-text="Calls that apps make are recorded here."></ui-content-unavailable-view>
      {:else if !app.traceFailure}
        <ui-content-unavailable-view layout="compact" heading-level="2" configuration="loading" role="status"
          text="Reading what was recorded"></ui-content-unavailable-view>
      {/if}

    {:else if app.view === 'probes' && !app.capabilities.probes}
      <!-- Decision 012: the qualified node runs no probes, so Try It says so rather than offering a Run that cannot work. -->
      <ui-content-unavailable-view layout="compact" heading-level="2" image="play.circle" data-testid="probes-unavailable"
        text="Probes Unavailable" secondary-text="This node provides application logs. Sample probes need a node that records traces."></ui-content-unavailable-view>

    {:else if app.view === 'probes'}
      <ul class="ui-list ui-list--grouped-media rows" aria-label="Probes" data-testid="probe-list">
        {#each probes as probe (probe.id)}
          {@const run = app.probeRun?.kind === probe.id ? app.probeRun : null}
          <li>
            <button id={'probe-' + probe.id} class="ui-list-row ui-list-row--media" type="button" data-testid="probe-row" data-probe={probe.id}
              aria-current={!app.compact && probe.id === app.probe ? 'true' : undefined} onclick={() => chooseProbe(probe.id)}>
              <span class="ui-list-content">
                <span class="ui-list-headline">
                  <ui-image-view image={probe.symbol} point-size="17" tint-color="var(--ui-tint)" aria-hidden="true"></ui-image-view>
                  <span class="ui-list-title">{probe.title}</span>
                </span>
                <span class="ui-list-subtitle ui-list-secondary">{probe.explain}</span>
                {#if run}
                  <span class="ui-list-footnote ui-list-secondary">
                    {#if run.running}<span>Running…</span>
                    {:else if run.result}<span class="ui-list-state" data-tone={run.failed ? 'red' : undefined}>{run.result}</span>{/if}
                  </span>
                {/if}
              </span>
              <ui-image-view class="ui-list-accessory ui-list-chevron ui-workspace-compact-accessory" image="chevron.forward"
                point-size="13" symbol-weight="semibold" tint-color="currentColor" aria-hidden="true"></ui-image-view>
            </button>
          </li>
        {/each}
      </ul>

    {:else}
      <ui-content-unavailable-view layout="compact" heading-level="2" configuration="loading" role="status"
        text="Reading what was recorded"></ui-content-unavailable-view>
    {/if}
  </div>
</section>
