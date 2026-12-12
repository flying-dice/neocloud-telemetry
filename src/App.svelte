<script>
  import { onMount } from 'svelte';
  import Detail from './Detail.svelte';
  import ListPane from './ListPane.svelte';
  import Sidebar from './Sidebar.svelte';
  import { app, setNavigation, start } from './telemetry.svelte.js';

  onMount(start);
</script>

<ui-window draws-system-chrome="false" tint-color="light-dark(#5549f3, #b3a7ff)">
  <main id="workspace" class="ui-workspace" class:show-primary={app.navOpen} class:show-detail={app.showDetail} data-testid="workspace">
    <Sidebar />
    <ListPane />
    <Detail />
    <button id="scrim" class="ui-workspace-scrim" type="button" tabindex="-1" aria-label="Close sidebar" hidden={!app.navOpen}
      onclick={() => setNavigation(false)}></button>
  </main>
  <div>
    {#if app.copy?.ok}
      <p class="ui-toast" role="status" data-testid="copy-status">
        <ui-image-view image="checkmark.circle.fill" point-size="17" tint-color="currentColor" aria-hidden="true"></ui-image-view>
        <span>{app.copy.fallback ? 'Copied the copy this window last read.' : 'Copied'}</span>
      </p>
    {/if}
  </div>
</ui-window>
