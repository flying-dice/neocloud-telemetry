<script>
  import { bar, clock, duration, fault, layerSymbol, layerTitle, layerTone, plural, severitySymbol, severityTone, timeline, titleCase } from './telemetry.js';
  import { app, chooseTrace, toggle } from './telemetry.svelte.js';

  let trace = $derived(app.detail);
  let steps = $derived(trace ? timeline(trace) : []);
  let failure = $derived(trace ? fault(trace) : null);
  let logs = $derived(trace ? trace.logs.slice().sort((a, b) => Date.parse(a.time) - Date.parse(b.time)) : []);
  let names = $derived(new Map(steps.map(({ span }) => [span.id, span.name])));
  /** The step a picked log was written in is marked in the timeline (story 007). */
  let marked = $derived(app.pick?.kind === 'span' ? app.pick.id : app.pick?.kind === 'log' ? logs[app.pick.id]?.span : null);
  const sortedAttributes = attributes => Object.entries(attributes).sort(([a], [b]) => a.localeCompare(b));
  const status = { ok: 'OK', error: 'Failed', unset: 'Not set' };
  // The card's glyphs, drawn about as wide as its SF Symbols (ink 17.5 for the page, 12.5 host, 18 backend, 14 a failed
  // step and 15 a trace log's severity); the Fleet glyph art is narrower at the same point size. 20 is the most a step's
  // glyph can take without making its 20 pt line, and so the timeline's rows, taller.
  const layerGlyphSize = { page: 20, host: 19, backend: 20 };
  const failedGlyphSize = 17;
  const logGlyphSize = 18;
</script>

{#if trace}
  <article class="ui-detail-stack detail trace" data-testid="trace-detail">
    <header class="ui-inspector-header ui-inspector-header--stacked">
      <h3 class="ui-inspector-header-title trace-title" data-testid="trace-title">{trace.call}</h3>
      <p class="trace-facts">{trace.app} · {duration(trace.durationMs)} · {plural(trace.spanCount, 'span')}</p>
      <p class="ui-mono-value ui-list-secondary trace-id"><span><time datetime={trace.started}>{clock(trace.started)}</time> · <span aria-label={'Trace ID ' + trace.trace}>{trace.trace}</span></span></p>
    </header>
    {#if app.detailGone}
      <p class="ui-callout" data-tone="gray" role="status" data-testid="trace-gone">
        <strong class="ui-callout-title">
          <ui-image-view image="clock.arrow.circlepath" point-size="17" tint-color="currentColor" aria-hidden="true"></ui-image-view>
          This trace is no longer kept.
        </strong>
        <span>This is the last copy this window read.</span>
      </p>
    {/if}
    {#if failure}
      <p class="ui-callout fault" data-tone="red" data-testid="fault">
        <strong class="ui-callout-title">
          <ui-image-view image="exclamationmark.circle.fill" point-size="17" tint-color="currentColor" aria-hidden="true"></ui-image-view>
          {failure.title}
        </strong>
        <span>{failure.detail}</span>
      </p>
    {/if}
    <section class="ui-section" aria-labelledby="timeline-title">
      <h3 id="timeline-title" class="ui-section-header">Timeline</h3>
      <p class="scale ui-list-secondary" aria-hidden="true"><span>0 ms</span><span>{duration(trace.durationMs)}</span></p>
      <ul class="ui-list steps" data-testid="timeline">
        {#each steps as { span, depth } (span.id)}
          {@const failed = span.status === 'error'}
          {@const expanded = app.pick?.kind === 'span' && app.pick.id === span.id}
          {@const place = bar(span, trace)}
          <li>
            <button class="ui-list-row step" type="button" data-testid="span-row" data-span={span.id} data-depth={depth}
              aria-expanded={expanded} aria-current={marked === span.id ? 'true' : undefined} style:--depth={Math.min(depth, 4)}
              aria-label={span.name + ', ' + layerTitle(span.layer) + ', ' + span.app + ', ' + duration(span.durationMs) + ', starts at '
                + span.startMs + ' milliseconds' + (failed ? ', failed' : '')}
              onclick={() => toggle('span', span.id)}>
              <span class="ui-list-content">
                <span class="step-line">
                  <span class="ui-mono-value step-name" data-tone={failed ? 'red' : undefined}>
                    <ui-image-view image={failed ? 'exclamationmark.circle' : layerSymbol[span.layer]}
                      point-size={failed ? failedGlyphSize : layerGlyphSize[span.layer]} tint-color="currentColor"></ui-image-view>
                    <span>{span.name}</span>
                  </span>
                  <span class="ui-list-state" data-tone={layerTone[span.layer]}>{layerTitle(span.layer)}</span>
                  <span class="step-duration">{duration(span.durationMs)}</span>
                </span>
                <span class="track">
                  <span class="bar" class:failed data-tone={layerTone[span.layer]} style:--start={place.start} style:--width={place.width}></span>
                </span>
              </span>
            </button>
            {#if expanded}
              <ul class="ui-list ui-list--inset-grouped" aria-label={span.name + ' details'} data-testid="span-details">
                {#each [['Layer', layerTitle(span.layer)], ['App', span.app], ['Status', status[span.status]], ['Started', '+' + span.startMs + ' ms'],
                  ['Duration', duration(span.durationMs)], ['Span ID', span.id], ...sortedAttributes(span.attributes)] as [key, value] (key)}
                  <li class="ui-list-row ui-list-row--value">
                    <span class="ui-list-key">{key}</span>
                    <span class="ui-list-value" class:ui-list-value--mono={key === 'Span ID' || !['Layer', 'App', 'Status', 'Started', 'Duration'].includes(key)}>{value}</span>
                  </li>
                {/each}
              </ul>
            {/if}
          </li>
        {/each}
      </ul>
    </section>
    <section class="ui-section" aria-labelledby="trace-logs-title">
      <h3 id="trace-logs-title" class="ui-section-header">Trace Logs</h3>
      {#if logs.length}
        <ul class="ui-list trace-log-list" data-testid="trace-logs">
          {#each logs as log, index (index)}
            {@const expanded = app.pick?.kind === 'log' && app.pick.id === index}
            <li>
              <button class="ui-list-row" type="button" data-testid="trace-log-row"
                aria-expanded={expanded} aria-label={titleCase(log.severity) + ', ' + log.message + ', ' + layerTitle(log.layer) + ', ' + clock(log.time)}
                onclick={() => toggle('log', index)}>
                <span class="ui-list-content log-line" data-tone={severityTone[log.severity]}>
                  <ui-image-view image={severitySymbol[log.severity]} point-size={logGlyphSize} tint-color="currentColor" aria-hidden="true"></ui-image-view>
                  <span>{log.message}</span>
                </span>
              </button>
              {#if expanded}
                <ul class="ui-list ui-list--inset-grouped" aria-label="Log details" data-testid="trace-log-details">
                  {#each [['Severity', titleCase(log.severity)], ['Layer', layerTitle(log.layer)], ['App', log.app], ['Time', clock(log.time)],
                    ['Step', log.span ? names.get(log.span) ?? log.span : 'None'], ...sortedAttributes(log.attributes ?? {})] as [key, value] (key)}
                    <li class="ui-list-row ui-list-row--value">
                      <span class="ui-list-key">{key}</span><span class="ui-list-value">{value}</span>
                    </li>
                  {/each}
                </ul>
              {/if}
            </li>
          {/each}
        </ul>
      {:else}
        <p class="ui-section-footer">Nothing was logged in this trace.</p>
      {/if}
    </section>
  </article>
{:else}
  <div class="ui-detail-stack detail" data-testid="trace-detail">
    {#if app.trace && app.detailFailure}
      <ui-content-unavailable-view layout="compact" heading-level="3" image="exclamationmark.triangle" role="status" text="Trace Didn’t Load"
        secondary-text={app.detailFailure}>
        <button class="ui-action-button" type="button" data-testid="trace-retry" onclick={() => chooseTrace(app.trace)}>Try Again</button>
      </ui-content-unavailable-view>
    {:else if app.trace && app.detailGone}
      <ui-content-unavailable-view layout="compact" heading-level="3" image="clock.arrow.circlepath" role="status" text="Trace No Longer Kept"
        secondary-text="This host keeps traces in memory only, so it may have restarted. Pick another trace from the list."></ui-content-unavailable-view>
    {:else if app.trace}
      <ui-content-unavailable-view layout="compact" heading-level="3" configuration="loading" role="status"
        text="Reading what was recorded"></ui-content-unavailable-view>
    {:else if app.capabilities.traces}
      <ui-content-unavailable-view layout="compact" heading-level="3" image="point.3.connected.trianglepath.dotted" text="Select a Trace"
        secondary-text="Choose a trace to read its timeline."></ui-content-unavailable-view>
    {/if}
  </div>
{/if}
