import { syncExperiencePanelHeight } from './panel-sync.js';

export const GITHUB_USERNAME = 'SutirthaMukherjee2004';

const LANG_COLORS = {
    'Python': '#3572A5', 'Jupyter Notebook': '#DA5B0B', 'HTML': '#E34C26',
    'CSS': '#563D7C', 'JavaScript': '#F1E05A', 'C++': '#F34B7D', 'C': '#555555',
    'TeX': '#3D6117', 'Shell': '#89E051', 'R': '#198CE7', 'Julia': '#A270E4',
    'Other': '#8b949e'
};

async function fetchAllRepos(url) {
    let repos = [], nextUrl = url;
    while (nextUrl) {
        const response = await fetch(nextUrl);
        if (!response.ok) throw new Error(`GitHub API Error: ${response.status}`);
        repos = repos.concat(await response.json());
        const linkHeader = response.headers.get('Link');
        nextUrl = null;
        if (linkHeader) {
            const nextLink = linkHeader.split(',').find(s => s.includes('rel="next"'));
            if (nextLink) nextUrl = nextLink.match(/<(.*?)>/)[1];
        }
    }
    return repos;
}

export async function fetchGitHubData() {
    try {
        const repos = await fetchAllRepos(`https://api.github.com/users/${GITHUB_USERNAME}/repos?per_page=100`);
        renderRepositories(repos);
        renderLanguageBar(repos);
    } catch (error) {
        console.error('Failed to fetch GitHub data:', error);
        document.getElementById('github-repos-container').innerHTML = `<p style="text-align:center; font-size: 0.9em; color: #ff6b6b;">Could not load repos.</p>`;
        syncExperiencePanelHeight();
    }
}

function renderRepositories(repos) {
    const container = document.getElementById('github-repos-container');
    container.innerHTML = '';
    repos.sort((a, b) => new Date(b.pushed_at) - new Date(a.pushed_at));
    repos.forEach(repo => {
        const repoEl = document.createElement('div');
        repoEl.className = 'repo-card-compact';
        const lastUpdated = new Date(repo.updated_at).toLocaleDateString();
        repoEl.innerHTML = `
            <a href="${repo.html_url}" target="_blank" rel="noopener noreferrer">${repo.name}</a>
            <div class="repo-stats-compact">
                <span><i class="bi bi-star"></i> ${repo.stargazers_count}</span>
                <span><i class="bi bi-diagram-2"></i> ${repo.forks_count}</span>
                <span>Updated ${lastUpdated}</span>
            </div>`;
        container.appendChild(repoEl);
    });
    capRepoListToThree(container);
    syncExperiencePanelHeight();
}

function capRepoListToThree(container) {
    const cards = Array.from(container.querySelectorAll('.repo-card-compact'));
    if (!cards.length) return;
    if (cards.length <= 3) {
        container.style.maxHeight = 'none';
        return;
    }
    let height = 0;
    cards.slice(0, 3).forEach(card => {
        const styles = window.getComputedStyle(card);
        height += card.offsetHeight + parseFloat(styles.marginTop) + parseFloat(styles.marginBottom);
    });
    container.style.maxHeight = Math.ceil(height) + 'px';
}

function renderLanguageBar(repos) {
    const langStats = {};
    repos.forEach(repo => {
        if (repo.language === 'Jupyter Notebook') {
            langStats['Python'] = (langStats['Python'] || 0) + 0.5;
            langStats['Julia'] = (langStats['Julia'] || 0) + 0.5;
        } else if (repo.language) {
            langStats[repo.language] = (langStats[repo.language] || 0) + 1;
        }
    });
    langStats['C++'] = (langStats['C++'] || 0) + 1;

    const total = Object.values(langStats).reduce((s, c) => s + c, 0);
    if (total === 0) return;

    const bar = document.getElementById('language-bar');
    const legend = document.getElementById('language-legend');
    bar.innerHTML = ''; legend.innerHTML = '';

    for (const [lang, count] of Object.entries(langStats).sort((a,b) => b[1] - a[1])) {
        const percentage = (count / total) * 100;
        const color = LANG_COLORS[lang] || LANG_COLORS['Other'];
        bar.innerHTML += `<div class="lang-segment" style="width: ${percentage}%; background-color: ${color};" title="${lang}: ${percentage.toFixed(1)}%"></div>`;
        legend.innerHTML += `<div class="legend-item"><div class="legend-color-box" style="background-color: ${color};"></div>${lang}</div>`;
    }
    syncExperiencePanelHeight();
}
