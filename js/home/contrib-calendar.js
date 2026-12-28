import { GITHUB_USERNAME } from './github.js';
import { syncExperiencePanelHeight } from './panel-sync.js';

// GitHub-style contribution calendar, no external library.
export async function renderContribCalendar() {
    var box = document.getElementById('github-calendar');
    if (!box) return;
    var LV = ['', 'l1', 'l2', 'l3', 'l4'];
    var MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
    try {
        var res = await fetch('https://github-contributions-api.jogruber.de/v4/' + GITHUB_USERNAME + '?y=last');
        if (!res.ok) throw new Error('HTTP ' + res.status);
        var data = await res.json();
        var days = data.contributions || [];
        if (!days.length) throw new Error('no data');

        var total = 0;
        days.forEach(function (d) { total += (d.count || 0); });

        // group days into week-columns (row = weekday, 0=Sun .. 6=Sat)
        var weeks = [], cur = null;
        days.forEach(function (d) {
            var wd = new Date(d.date + 'T00:00:00').getDay();
            if (!cur || wd === 0) { cur = [null,null,null,null,null,null,null]; weeks.push(cur); }
            cur[wd] = d;
        });

        // month labels above the week where a new month begins
        var months = '', lastM = -1;
        weeks.forEach(function (w) {
            var first = null; for (var i = 0; i < 7; i++) { if (w[i]) { first = w[i]; break; } }
            var dt = first ? new Date(first.date + 'T00:00:00') : null;
            if (dt && dt.getMonth() !== lastM && dt.getDate() <= 7) { months += '<span>' + MON[dt.getMonth()] + '</span>'; lastM = dt.getMonth(); }
            else { months += '<span></span>'; }
        });

        var cols = '';
        weeks.forEach(function (w) {
            cols += '<div class="ghc-col">';
            for (var r = 0; r < 7; r++) {
                var d = w[r];
                var lvl = d ? (d.level || 0) : 0;
                var t = d ? ((d.count || 0) + ' contribution' + (d.count === 1 ? '' : 's') + ' on ' + d.date) : '';
                cols += '<div class="ghc-cell ' + (LV[lvl] || '') + '" title="' + t + '"></div>';
            }
            cols += '</div>';
        });

        box.className = 'calendar ghc';
        box.innerHTML =
            '<div class="ghc-total">' + total + ' contributions in the last year</div>' +
            '<div class="ghc-body">' +
                '<div class="ghc-daycol"><span></span><span>Mon</span><span></span><span>Wed</span><span></span><span>Fri</span><span></span></div>' +
                '<div><div class="ghc-months">' + months + '</div><div class="ghc-cols">' + cols + '</div></div>' +
            '</div>' +
            '<div class="ghc-legend">Less <span class="ghc-cell"></span><span class="ghc-cell l1"></span><span class="ghc-cell l2"></span><span class="ghc-cell l3"></span><span class="ghc-cell l4"></span> More</div>';
    } catch (e) {
        box.className = 'calendar ghc';
        box.innerHTML = '<p class="ghc-msg">Live contributions appear on the deployed site / in a normal browser tab. ' +
            '<a href="https://github.com/' + GITHUB_USERNAME + '" target="_blank">View on GitHub &rarr;</a></p>';
    }
    syncExperiencePanelHeight();
}
