/**
 * Shared Markdown + LaTeX render for AI content.
 * Depends on global: marked, renderMathInElement (katex auto-render).
 * Fallback: plain text (escaped) if missing or on error.
 * Supports: $$ $ \( \) \[ \], and AI-style ( ) and [ ] for math.
 */
(function () {
  'use strict';

  function escapeForHtml(text) {
    if (text == null) return '';
    var div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }

  /** Find matching ')' for '(' at openIdx; count nesting, skip inside {}. */
  function findMatchingParen(str, openIdx) {
    var depth = 1;
    var i = openIdx + 1;
    while (i < str.length) {
      var c = str.charAt(i);
      if (c === '(') depth++;
      else if (c === ')') { depth--; if (depth === 0) return i; }
      i++;
    }
    return -1;
  }

  /** Find matching ']' for '[' at openIdx; count nesting. */
  function findMatchingBracket(str, openIdx) {
    var depth = 1;
    var i = openIdx + 1;
    while (i < str.length) {
      var c = str.charAt(i);
      if (c === '[') depth++;
      else if (c === ']') { depth--; if (depth === 0) return i; }
      i++;
    }
    return -1;
  }

  /** Convert AI-style ( ... ) and [ ... ] to \( \) and \[ \] when content looks like LaTeX. */
  function preprocessMathDelimiters(str) {
    var out = '';
    var i = 0;

    while (i < str.length) {
      var openBracket = str.indexOf('[', i);
      var openParen = str.indexOf('(', i);

      var atLineStart = function (idx) {
        if (idx <= 0) return true;
        var prev = str.slice(0, idx);
        return /[\r\n]\s*$/.test(prev) || prev.trim() === '';
      };

      if (openBracket !== -1 && atLineStart(openBracket)) {
        var closeBracket = findMatchingBracket(str, openBracket);
        if (closeBracket !== -1) {
          var block = str.slice(openBracket + 1, closeBracket);
          if (block.indexOf('\\') !== -1) {
            out += str.slice(i, openBracket) + '\\[' + block + '\\]';
            i = closeBracket + 1;
            continue;
          }
        }
      }

      if (openParen !== -1) {
        var closeParen = findMatchingParen(str, openParen);
        if (closeParen !== -1) {
          var inner = str.slice(openParen + 1, closeParen);
          if (inner.indexOf('\\') !== -1) {
            out += str.slice(i, openParen) + '\\(' + inner + '\\)';
            i = closeParen + 1;
            continue;
          }
        }
      }

      var next = str.length;
      if (openBracket !== -1 && (openParen === -1 || openBracket < openParen)) next = openBracket;
      else if (openParen !== -1) next = openParen;
      out += str.slice(i, next + 1);
      i = next + 1;
    }

    return out;
  }

  var KATEX_DELIMITERS = [
    { left: '$$', right: '$$', display: true },
    { left: '$', right: '$', display: false },
    { left: '\\(', right: '\\)', display: false },
    { left: '\\[', right: '\\]', display: true }
  ];

  function renderMarkdownWithMath(container, text) {
    if (!container) return;
    container.innerHTML = '';
    if (text == null || String(text).trim() === '') return;

    var str = String(text);
    str = preprocessMathDelimiters(str);
    try {
      if (typeof marked === 'undefined') {
        container.innerHTML = escapeForHtml(str);
        return;
      }
      if (typeof marked.setOptions === 'function') {
        marked.setOptions({ gfm: true });
      }
      container.innerHTML = marked.parse(str);
      if (typeof renderMathInElement === 'function') {
        renderMathInElement(container, {
          delimiters: KATEX_DELIMITERS,
          throwOnError: false
        });
      }
    } catch (e) {
      container.innerHTML = escapeForHtml(str);
    }
  }

  window.renderMarkdownWithMath = renderMarkdownWithMath;
})();
