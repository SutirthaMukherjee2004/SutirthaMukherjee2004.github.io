// Draws the formulas between dollar signs in every [data-formulas] element with KaTeX.
const SOURCE = 'https://cdnjs.cloudflare.com/ajax/libs/KaTeX/0.16.8/';

const load = (file) => new Promise((resolve, reject) => {
  const script = document.createElement('script');
  script.src = SOURCE + file;
  script.onload = resolve;
  script.onerror = reject;
  document.head.append(script);
});

const texts = [...document.querySelectorAll('[data-formulas]')].filter((element) => element.textContent.includes('$'));
if (texts.length) {
  await load('katex.min.js');
  await load('contrib/auto-render.min.js');
  texts.forEach((element) => window.renderMathInElement(element, {
    delimiters: [{ left: '$$', right: '$$', display: true }, { left: '$', right: '$', display: false }],
    throwOnError: false,
  }));
}
