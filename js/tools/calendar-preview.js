// 53 weeks x 7 days, mostly empty (gray) with scattered contributions
var g = document.getElementById('grid'), lv = ['', 'l1', 'l2', 'l3', 'l4'];
for (var i = 0; i < 53 * 7; i++) {
  var c = document.createElement('div');
  var r = Math.random();
  var level = r > 0.90 ? 4 : r > 0.83 ? 3 : r > 0.74 ? 2 : r > 0.6 ? 1 : 0;
  c.className = 'cell' + (lv[level] ? ' ' + lv[level] : '');
  g.appendChild(c);
}
