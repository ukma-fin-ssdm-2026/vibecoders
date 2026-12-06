"""Спільний Node.js-харнес для запуску реального app.js в ізольованому vm-контексті.

Код цього файлу написано ШІ-агентом Antigravity (Gemini). Верифіковано автоматичними тестами
(test_web.py, test_web_app_js.py, reliability/test_reliability_frontend.py) і переглядом у pull request.
"""

# fmt: off
import json
import shutil
import subprocess
from pathlib import Path

import pytest

NODE = shutil.which("node")
APP_JS = Path(__file__).resolve().parents[1] / "web" / "app.js"

HARNESS = """
const fs = require('fs');
const vm = require('vm');

function makeStorage() {
  const data = {};
  return {
    getItem: (key) => (key in data ? data[key] : null),
    setItem: (key, value) => { data[key] = String(value); },
    removeItem: (key) => { delete data[key]; }
  };
}

function makeElement(tag) {
  const children = [];
  return {
    tagName: String(tag || 'div').toUpperCase(),
    nodeType: 1,
    className: '',
    style: {},
    attributes: {},
    children,
    get firstChild() { return children.length > 0 ? children[0] : null; },
    appendChild(node) { children.push(node); return node; },
    removeChild(node) {
      const idx = children.indexOf(node);
      if (idx !== -1) children.splice(idx, 1);
      return node;
    },
    setAttribute(k, v) { this.attributes[k] = String(v); },
    addEventListener() {}
  };
}

function makeDocument() {
  return {
    createTextNode: (text) => ({ nodeType: 3, textContent: String(text) }),
    createElement: (tag) => makeElement(tag)
  };
}

const activeTimers = new Set();
const logged = [];

function load(overrides) {
  const context = Object.assign({
    window: { location: { pathname: '/app/games.html', search: '', href: '' } },
    document: makeDocument(),
    localStorage: makeStorage(),
    sessionStorage: makeStorage(),
    AbortController,
    setTimeout: (fn, ms) => { const id = setTimeout(fn, ms); activeTimers.add(id); return id; },
    clearTimeout: (id) => { activeTimers.delete(id); clearTimeout(id); },
    console: { error: (...args) => logged.push(args.join(' ')) }
  }, overrides);
  vm.runInNewContext(fs.readFileSync(process.argv[1], 'utf8'), context);
  return { app: context.window.App, context };
}

function jsonResponse(status, payload, extraHeaders = {}) {
  const headers = Object.assign({ 'content-type': 'application/json' }, extraHeaders);
  return {
    ok: status >= 200 && status < 300,
    status,
    statusText: 'stub',
    headers: {
      get: (name) => {
        if (name in headers) return headers[name];
        const lower = name.toLowerCase();
        for (const key of Object.keys(headers)) {
          if (key.toLowerCase() === lower) return headers[key];
        }
        return null;
      }
    },
    json: async () => payload,
    text: async () => JSON.stringify(payload)
  };
}

function abortable(opts) {
  return new Promise((resolve, reject) => {
    opts.signal.addEventListener('abort', () => reject(new Error('aborted')));
  });
}

async function outcome(promise) {
  try {
    return { value: await promise };
  } catch (error) {
    return {
      error: {
        code: error.code,
        status: error.status,
        message: error.message,
        retryAfter: error.retryAfter,
        details: error.details
      }
    };
  }
}
"""


def run_node(body, *args):
    """Виконує JS-сценарій у Node.js поверх HARNESS і повертає розпарсений JSON."""
    completed = subprocess.run(
        [NODE, "-e", HARNESS + body, str(APP_JS), *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )
    return json.loads(completed.stdout)


needs_node = pytest.mark.skipif(NODE is None, reason="Node.js is required to exercise the browser JavaScript")
