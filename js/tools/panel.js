// Runs inside the forms. The website around them (owner.js) reloads itself after a change.
const body = document.body;
if (window.parent !== window) {
  if ('changed' in body.dataset || 'done' in body.dataset) {
    window.parent.postMessage({ panel: 'done' in body.dataset ? 'done' : 'changed' }, window.location.origin);
  }
} else if ('done' in body.dataset) {
  window.location.href = '/';
}

document.querySelectorAll('[data-close]').forEach((button) => button.addEventListener('click', () => {
  if (window.parent !== window) window.parent.postMessage({ panel: 'close' }, window.location.origin);
  else window.location.href = '/';
}));

document.querySelectorAll('[data-confirm]').forEach((form) => {
  form.addEventListener('submit', (e) => { if (!window.confirm(form.dataset.confirm)) e.preventDefault(); });
});

// A big upload takes a while: say so, and do not send it twice.
document.querySelectorAll('form[enctype]').forEach((form) => form.addEventListener('submit', () => {
  const button = form.querySelector('.btn-primary');
  button.disabled = true;
  button.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>' + (button.dataset.busy || 'Saving…');
}));

document.querySelectorAll('[data-submit-on-change]').forEach((select) => {
  select.addEventListener('change', () => select.form.submit());
});

document.querySelectorAll('[data-filter-table]').forEach((input) => {
  const rows = document.getElementById(input.dataset.filterTable).tBodies[0].rows;
  input.addEventListener('input', () => {
    const query = input.value.toLowerCase();
    Array.from(rows).forEach((row) => { row.hidden = !row.textContent.toLowerCase().includes(query); });
  });
});

// Formatting buttons: wrap the selected text in a tag.
document.querySelectorAll('[data-tags-for] [data-tag]').forEach((button) => {
  button.addEventListener('click', () => {
    const area = document.getElementById(button.parentElement.dataset.tagsFor);
    const selected = area.value.slice(area.selectionStart, area.selectionEnd);
    let open = '<' + button.dataset.tag + '>';
    let close = '</' + button.dataset.tag + '>';
    if (button.dataset.tag === 'a') {
      const href = window.prompt('Link address:', 'https://');
      if (!href) return;
      open = '<a href="' + href.replace(/"/g, '%22') + '">';
    } else if (button.dataset.tag === 'li') {
      open = '<ul>\n<li>';
      close = '</li>\n</ul>';
    }
    area.setRangeText(open + selected + close, area.selectionStart, area.selectionEnd, 'end');
    area.focus();
  });
});
