// Keeps the Experience timeline exactly as tall as the sidebar next to it.
function syncTimelineLineHeight() {
    const timeline = document.querySelector('.timeline');
    if (!timeline) return;
    const dots = timeline.querySelectorAll('.timeline-dot');
    if (!dots.length) return;
    const lineTop = 25;
    const lastDot = dots[dots.length - 1];
    const timelineRect = timeline.getBoundingClientRect();
    const lastRect = lastDot.getBoundingClientRect();
    const lastCenter = lastRect.top - timelineRect.top + timeline.scrollTop + (lastRect.height / 2);
    timeline.style.setProperty('--timeline-line-height', Math.max(40, Math.ceil(lastCenter - lineTop)) + 'px');
}

export function syncExperiencePanelHeight() {
    const wrapper = document.querySelector('.main-content-wrapper');
    const right = document.querySelector('.right-sidebar');
    const timeline = document.querySelector('.timeline');
    const repoPane = document.getElementById('github-repos-container');
    if (!wrapper || !right) return;
    syncTimelineLineHeight();
    if (window.matchMedia('(max-width: 1200px)').matches) {
        wrapper.style.removeProperty('--experience-panel-height');
        if (timeline) {
            timeline.style.removeProperty('height');
            timeline.style.removeProperty('max-height');
        }
        syncTimelineLineHeight();
        return;
    }
    wrapper.style.removeProperty('--experience-panel-height');
    window.requestAnimationFrame(() => {
        const styles = window.getComputedStyle(wrapper);
        const padding = parseFloat(styles.paddingTop) + parseFloat(styles.paddingBottom);
        wrapper.style.setProperty('--experience-panel-height', Math.ceil(right.scrollHeight + padding) + 'px');
        window.requestAnimationFrame(() => {
            if (!timeline || !repoPane) return;
            const repoBottom = repoPane.getBoundingClientRect().bottom;
            const timelineTop = timeline.getBoundingClientRect().top;
            const alignedHeight = Math.max(220, Math.ceil(repoBottom - timelineTop));
            timeline.style.height = alignedHeight + 'px';
            timeline.style.maxHeight = alignedHeight + 'px';
            syncTimelineLineHeight();
        });
    });
}

export function initPanelSync() {
  window.addEventListener('resize', syncExperiencePanelHeight);
  setTimeout(syncExperiencePanelHeight, 350);
}
