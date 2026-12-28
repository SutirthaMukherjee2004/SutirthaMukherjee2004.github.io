import { fitToView } from './graph.js';

export function showIntro() {
    const introText = document.getElementById('introText');
    const graph = document.getElementById('graph');
    introText.style.display = 'block';
    introText.style.opacity = '0.95';
    introText.style.transition = 'opacity 0.5s ease';
    graph.classList.remove('visible');
    graph.classList.add('opaque');
}

export function hideIntro() {
    const introText = document.getElementById('introText');
    const graph = document.getElementById('graph');
    introText.style.opacity = '0';
    introText.style.transition = 'opacity 1s ease';
    graph.classList.remove('opaque');
    graph.classList.add('visible');
    setTimeout(() => {
        introText.style.display = 'none';
    }, 1000);
    // Re-fit so the entire graph is visible once the intro clears.
    setTimeout(() => { fitToView(600); }, 120);
}
