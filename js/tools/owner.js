// The owner's buttons: forms open in a window over the page, which reloads after a change.
const dialog = document.querySelector('.owner-dialog');
const frame = dialog.querySelector('iframe');
const cloud = document.querySelector('.owner-status');
let changed = false;

function open(url) {
  document.querySelectorAll('.owner-bar details[open]').forEach((menu) => { menu.open = false; });
  frame.src = url;
  dialog.showModal();
}

function close() {
  dialog.close();
}

dialog.addEventListener('close', () => {
  if (changed) window.location.reload();
  else frame.src = 'about:blank';
});
dialog.querySelector('.owner-close').addEventListener('click', close);

window.addEventListener('message', (event) => {
  if (event.origin !== window.location.origin || !event.data || !event.data.panel) return;
  if (event.data.panel !== 'close') changed = true;
  if (event.data.panel !== 'changed') close();
});

// Capture phase: an edit button inside a card must not follow the card's link.
document.addEventListener('click', (event) => {
  const button = event.target.closest('[data-popup]');
  if (button) {
    event.preventDefault();
    event.stopPropagation();
    open(button.dataset.popup);
  } else if (!event.target.closest('.owner-bar details')) {
    document.querySelectorAll('.owner-bar details[open]').forEach((menu) => { menu.open = false; });
  }
}, true);

async function showStatus() {
  const status = await fetch('/admin/status').then((r) => r.json()).catch(() => null);
  if (!status) return;
  const [icon, title] = status.busy ? ['bi-arrow-repeat', 'Sending your changes to the live website…']
    : status.ok === false ? ['bi-exclamation-triangle-fill', 'Publishing failed: ' + status.message]
      : status.pending ? ['bi-cloud-upload', 'Not on the live website yet. Click to publish.']
        : ['bi-cloud-check-fill', 'The live website is up to date (' + status.time + ')'];
  cloud.firstElementChild.className = 'bi ' + icon;
  cloud.title = title;
  if (status.busy) setTimeout(showStatus, 2500);
}
showStatus();
