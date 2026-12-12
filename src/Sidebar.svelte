<script>
  import { app, navigate, setNavigation } from './telemetry.svelte.js';

  const sections = [
    { id: 'traces', title: 'Traces', symbol: 'point.3.connected.trianglepath.dotted' },
    { id: 'logs', title: 'Logs', symbol: 'text.alignleft' },
  ];
</script>

<aside id="sidebar" class="ui-workspace-primary ui-workspace-pane" aria-labelledby="sidebar-title" data-testid="sidebar"
  inert={!app.navOpen && !app.wide}>
  <header class="ui-title-bar ui-title-bar--centered">
    <button id="sidebar-close" class="ui-toolbar-icon ui-toolbar-icon--glass ui-workspace-toggle" type="button" aria-label="Close sidebar"
      data-testid="sidebar-close" onclick={() => setNavigation(false)}>
      <ui-image-view image="chevron.backward" point-size="19" symbol-weight="medium" aria-hidden="true"></ui-image-view>
    </button>
    <h2 id="sidebar-title" class="ui-title-bar-title" tabindex="-1">Telemetry</h2>
  </header>
  <div class="ui-workspace-scroll ui-sidebar-content sidebar">
    <nav class="ui-section" aria-label="Activity">
      <h3 class="ui-section-header ui-list-secondary">Activity</h3>
      <ul class="ui-list ui-list--spaced">
        {#each sections as section (section.id)}
          <li>
            <button id={'nav-' + section.id} class="ui-list-row ui-list-row--sidebar" type="button" data-testid={'nav-' + section.id}
              aria-current={app.view === section.id ? 'true' : undefined} onclick={() => navigate(section.id)}>
              <span class="ui-list-media"><ui-image-view image={section.symbol} point-size="20" tint-color="currentColor" aria-hidden="true"></ui-image-view></span>
              <span class="ui-list-title">{section.title}</span>
            </button>
          </li>
        {/each}
      </ul>
    </nav>
    <!-- Try It (story 013): its own island, as on the card. A provider without probes says so when it is opened. -->
    <ul class="ui-list" aria-label="Try It">
      <li>
        <button id="nav-probes" class="ui-list-row ui-list-row--sidebar ui-list-row--card" type="button" data-testid="nav-probes"
          aria-current={app.view === 'probes' ? 'true' : undefined} onclick={() => navigate('probes')}>
          <span class="ui-list-media"><ui-image-view image="play.circle" point-size="26" tint-color="currentColor" aria-hidden="true"></ui-image-view></span>
          <span class="ui-list-title">Try It</span>
        </button>
      </li>
    </ul>
    <ul class="ui-list ui-list--inset-grouped retention">
      <li class="ui-list-row ui-list-row--sidebar">
        <span class="ui-list-media ui-list-secondary"><ui-image-view image="info.circle" point-size="15" tint-color="currentColor" aria-hidden="true"></ui-image-view></span>
        <!-- Traces are held in host memory (decision 003); logs are kept as long as the node keeps them (decision 012). -->
        <p class="ui-section-footer">{app.capabilities.traces ? 'Stored in host memory' : 'Log retention is set by the node.'}</p>
      </li>
    </ul>
  </div>
</aside>
