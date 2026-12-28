export function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text != null) node.textContent = text;
  return node;
}

export function qsa(selector, root = document) {
  return Array.from(root.querySelectorAll(selector));
}
