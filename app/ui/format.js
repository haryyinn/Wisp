// Turns the model's Markdown and LaTeX into safe HTML.
// Everything is escaped first, so text from the model can never become working HTML.

function formatMessage(source) {
  const kept = [];
  const keep = (html) => `\uE000${kept.push(html) - 1}\uE000`;
  const escape = (text) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const maths = (latex, display) => {
    const html = temml.renderToString(latex.trim(), { displayMode: display, throwOnError: false });
    return keep(display ? `<span class="maths">${html}</span>` : html);
  };

  // Set code and maths aside so the rules below leave them alone.
  let text = source.replace(/\uE000/g, "")
    .replace(/^[ \t]*```[^\n]*\n([\s\S]*?)(?:^[ \t]*```[ \t]*$|$(?![\s\S]))/gm, (_, code) =>
      `\n${keep(`<div class="code"><button type="button">Copy</button><pre><code>${escape(code.trimEnd())}</code></pre></div>`)}\n`)
    .replace(/`([^`\n]+)`/g, (_, code) => keep(`<code>${escape(code)}</code>`))
    .replace(/\\\[([\s\S]+?)\\\]|\$\$([\s\S]+?)\$\$/g, (_, a, b) => maths(a || b, true))
    .replace(/\\\(([\s\S]+?)\\\)/g, (_, latex) => maths(latex, false))
    .replace(/\$(?!\s)([^$\n]+?)(?<!\s)\$(?!\d)/g, (_, latex) => maths(latex, false));

  const inline = (line) => escape(line)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^\w*])\*(?!\s)([^*]+?)\*(?!\w)/g, "$1<em>$2</em>")
    .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, "$1 ($2)");

  const cells = (line) => line.trim().replace(/^\||\|$/g, "").split("|").map((cell) => inline(cell.trim()));
  const html = [];
  const lines = text.split("\n");

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    let match;
    if (!line.trim() || /^\s*([-*_])(\s*\1){2,}\s*$/.test(line)) continue;

    if ((match = line.match(/^(#{1,6})\s+(.*)/))) {
      const level = Math.min(match[1].length + 1, 4);
      html.push(`<h${level}>${inline(match[2])}</h${level}>`);
    } else if (line.includes("|") && /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/.test(lines[i + 1] || "")) {
      let table = `<tr>${cells(line).map((cell) => `<th>${cell}</th>`).join("")}</tr>`;
      for (i += 2; i < lines.length && lines[i].includes("|"); i++) {
        table += `<tr>${cells(lines[i]).map((cell) => `<td>${cell}</td>`).join("")}</tr>`;
      }
      i--;
      html.push(`<table>${table}</table>`);
    } else if ((match = line.match(/^\s*([-*•]|\d+[.)])\s+(.*)/))) {
      const numbered = /\d/.test(match[1]);
      const start = numbered ? ` start="${parseInt(match[1])}"` : "";
      let items = "";
      while (i < lines.length && (match = lines[i].match(/^\s*([-*•]|\d+[.)])\s+(.*)/)) && /\d/.test(match[1]) === numbered) {
        items += `<li>${inline(match[2])}</li>`;
        i++;
      }
      i--;
      html.push(numbered ? `<ol${start}>${items}</ol>` : `<ul>${items}</ul>`);
    } else if (/^\s*\uE000\d+\uE000\s*$/.test(line)) {
      html.push(line.trim());
    } else {
      const paragraph = [inline(line)];
      while (lines[i + 1]?.trim() && !/^\s*([-*•]\s|\d+[.)]\s|#{1,6}\s|\uE000\d+\uE000\s*$)/.test(lines[i + 1])) {
        paragraph.push(inline(lines[++i]));
      }
      html.push(`<p>${paragraph.join("<br>")}</p>`);
    }
  }
  return html.join("").replace(/\uE000(\d+)\uE000/g, (_, index) => kept[index]);
}
