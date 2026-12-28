import { runWhenIdle } from '../core/loading.js';
import { initBioCollapse } from './bio.js';
import { renderContribCalendar } from './contrib-calendar.js';
import { fetchGitHubData } from './github.js';
import { renderJourneyGraph } from './journey-graph.js';
import { initPanelSync } from './panel-sync.js';
import { initProjects } from './projects.js';
import { getJSON } from '../core/api.js';
import { initPubHistogram } from './pub-histogram.js';
import { tintTimelineCards } from './timeline-colors.js';

renderJourneyGraph();
initProjects();
getJSON('publications').then(initPubHistogram);
initBioCollapse();
initPanelSync();

// Decoration and third-party data wait until the page itself has rendered.
runWhenIdle(tintTimelineCards);
runWhenIdle(renderContribCalendar);
runWhenIdle(fetchGitHubData);
