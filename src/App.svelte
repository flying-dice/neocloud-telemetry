<script>
  import { onMount } from 'svelte';
  import BrokenPage from './BrokenPage.svelte';
  import Detail from './Detail.svelte';
  import ListPane from './ListPane.svelte';
  import Sidebar from './Sidebar.svelte';
  import { answerRenderAlert, app, setNavigation, start } from './telemetry.svelte.js';

  let alert = $state();
  onMount(start);
  // Render Error asks first (decision 009): a modal alert, Cancel leading and Run Probe trailing, not red.
  $effect(() => {
    if (app.confirmRender && !alert?.open) alert?.showModal();
    else if (!app.confirmRender && alert?.open) alert.close();
  });
</script>

<ui-window draws-system-chrome="false" tint-color="light-dark(#5549f3, #b3a7ff)">
  <main id="workspace" class="ui-workspace" class:show-primary={app.navOpen} class:show-detail={app.showDetail} data-testid="workspace">
    <Sidebar />
    <ListPane />
    <Detail />
    <button id="scrim" class="ui-workspace-scrim" type="button" tabindex="-1" aria-label="Close sidebar" hidden={!app.navOpen}
      onclick={() => setNavigation(false)}></button>
  </main>
  {#if app.capabilities.probes}
    <dialog class="ui-sheet" bind:this={alert} aria-labelledby="render-alert-title" aria-describedby="render-alert-message"
      data-testid="render-alert" onclose={() => { if (app.confirmRender) answerRenderAlert(false); }}>
      <h2 id="render-alert-title">Break This Page on Purpose?</h2>
      <p id="render-alert-message" class="ui-section-footer">The probe answers, then makes this window’s page fail to draw so a page error is recorded. Reload the window to recover.</p>
      <div class="ui-sheet-actions">
        <button class="ui-action-button" type="button" data-testid="render-cancel" onclick={() => answerRenderAlert(false)}>Cancel</button>
        <button class="ui-action-button ui-action-button--prominent" type="button" data-testid="render-run"
          onclick={() => answerRenderAlert(true)}>Run Probe</button>
      </div>
    </dialog>
  {/if}
  {#if app.broken}<BrokenPage />{/if}
  <div>
    {#if app.copy?.ok}
      <p class="ui-toast" role="status" data-testid="copy-status">
        <ui-image-view image="checkmark.circle.fill" point-size="17" tint-color="currentColor" aria-hidden="true"></ui-image-view>
        <span>{app.copy.fallback ? 'Copied the copy this window last read.' : 'Copied'}</span>
      </p>
    {/if}
  </div>
</ui-window>
