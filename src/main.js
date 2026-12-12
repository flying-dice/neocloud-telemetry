import { mount } from 'svelte';
import { keepControlsInTabOrder } from 'uikit-lit/foundation';
import './uikit.js';
import './style.css';
import App from './App.svelte';

// Safari and macOS WebKit skip buttons without a tabindex: keep rows and actions reachable by Tab.
keepControlsInTabOrder(document.body);
mount(App, { target: document.body });
