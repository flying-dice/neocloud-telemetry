import 'uikit-lit/styles/fleet-base';
import 'uikit-lit/styles/fleet-list';
import 'uikit-lit/styles/fleet-toolbar';
import 'uikit-lit/styles/fleet-workspace';
import 'uikit-lit/styles/fleet-dialog';
import '../node_modules/uikit-lit/dist/foundation/system-fonts.js';
import '../node_modules/uikit-lit/dist/components/templates/window.js';
import '../node_modules/uikit-lit/dist/components/atoms/button.js';
import '../node_modules/uikit-lit/dist/components/atoms/image-view.js';
import '../node_modules/uikit-lit/dist/components/atoms/search-text-field.js';
import '../node_modules/uikit-lit/dist/components/atoms/activity-indicator-view.js';
import '../node_modules/uikit-lit/dist/components/molecules/content-unavailable-view.js';
import { UIImage } from '../node_modules/uikit-lit/dist/foundation/image.js';
import { registerFleetSymbols } from 'uikit-lit/foundation';

// The Fleet apps' shared fallbacks (the graph, window and play glyphs), then the SF Symbols only this card and its prototype use.
registerFleetSymbols();
const files = import.meta.glob('../node_modules/@phosphor-icons/core/assets/{regular/{git-fork,warning-circle,info,clock-counter-clockwise,waveform,x-square},fill/warning-circle-fill}.svg', {
  eager: true, query: '?raw', import: 'default',
});
const icons = {
  'arrow.triangle.branch': 'regular/git-fork',
  'exclamationmark.circle': 'regular/warning-circle',
  'exclamationmark.circle.fill': 'fill/warning-circle-fill',
  'info': 'regular/info',
  'clock.arrow.circlepath': 'regular/clock-counter-clockwise',
  'waveform.path': 'regular/waveform',
  'rectangle.badge.xmark': 'regular/x-square',
};
UIImage.registerBundledSvgSymbols(Object.fromEntries(
  Object.entries(icons).map(([name, file]) => [name, files['../node_modules/@phosphor-icons/core/assets/' + file + '.svg']]),
));
