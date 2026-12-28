import { loadScript } from '../core/loading.js';

const COLOR_THIEF = 'https://cdnjs.cloudflare.com/ajax/libs/color-thief/2.3.0/color-thief.umd.js';

function applyTimelineLogoColors() {
    if (!window.ColorThief) return;
    const colorThief = new ColorThief();
    document.querySelectorAll('.timeline-item').forEach(item => {
        const img = item.querySelector('.job-icon img');
        const card = item.querySelector('.timeline-card');
        if (img && card) {
            const processImage = () => {
                try {
                    const dominantColor = colorThief.getColor(img);
                    const rgbaColor = `rgba(${dominantColor[0]}, ${dominantColor[1]}, ${dominantColor[2]}, 0.15)`;
                    card.style.setProperty('--logo-gradient', `linear-gradient(to top, ${rgbaColor} 0%, transparent 50%)`);
                } catch (e) { /* Non-critical enhancement. */ }
            };
            if (img.complete) processImage();
            else img.addEventListener('load', processImage, { once: true });
        }
    });
}

// Tints each card with the dominant colour of its logo.
export function tintTimelineCards() {
  loadScript(COLOR_THIEF).then(applyTimelineLogoColors).catch(() => {});
}
